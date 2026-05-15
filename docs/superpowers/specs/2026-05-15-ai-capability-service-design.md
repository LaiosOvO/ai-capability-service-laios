# AI 能力统一调用服务 — 设计文档

> 日期: 2026-05-15
> 范围: 90 分钟交付的双栈实现（Python + Go），含自主扩展能力

## 一、目标

提供一个统一 HTTP 入口，把多个 LLM 能力（capability）封装在一个稳定契约下：

```
POST /v1/capabilities/run { capability, input, request_id }
```

并允许服务端 agent **运行时自主扩展** 自己的 skill 与 MCP 能力（GitHub URL 或自然语言提示词驱动）。

## 二、技术栈

| 语言 | Web | LLM | 模型 |
|------|-----|-----|------|
| Python 3.13 | FastAPI | LangChain | GLM-4.6 (Coding Plan) |
| Go 1.22 | Gin | LangChainGo | GLM-4.6 (Coding Plan) |

GLM Endpoint: `https://open.bigmodel.cn/api/coding/paas/v4`，OpenAI 兼容协议。

## 三、统一响应契约

```jsonc
// 成功
{ "ok": true,  "data": {...}, "meta": { "request_id", "capability", "elapsed_ms" } }
// 失败
{ "ok": false, "error": {"code","message","details"}, "meta": {...} }
```

错误码统一表（两栈共享）：
- `CAPABILITY_NOT_FOUND` — 调用了未注册的 capability
- `INVALID_INPUT` — 入参缺失或类型错
- `LLM_ERROR` — 上游 GLM 调用失败
- `SKILL_INSTALL_FAILED` — GitHub clone / 解析失败
- `INTERNAL_ERROR` — 兜底

## 四、能力（Capabilities）

内置两个：

| 名称 | 输入 | 输出 |
|------|------|------|
| `text_summary` | `{text, max_length}` | `{result}` |
| `translate` | `{text, target_lang}` | `{result}` |

实现方式：调用 GLM Chat Completions（system + user prompt）。

## 五、自主扩展机制

### 接口

```
GET  /v1/skills                列出已安装 + 当前可用 skills
POST /v1/skills/install        { github_url } 或 { prompt }
GET  /v1/mcp/servers           列出已安装 + 已连接的 MCP
POST /v1/mcp/install           { github_url } 或 { prompt }
```

### Skill 元数据

每个 skill 仓库需包含 `skill.yaml`（或我们从 README 推断）：

```yaml
name: my_skill
version: 0.1.0
description: 一句话说明
entry_capability: my_skill_run    # 注册到 capability registry 的名字
runtime: python                   # python | http | shell
```

### Prompt 模式自主搜索流程

```
prompt
  ↓ (LLM 生成 GitHub 搜索关键词，3-5 个)
GitHub Search /search/repositories?q=...
  ↓ (top-N 仓库的 name/description/stars 给 LLM)
LLM 排序选最佳
  ↓
git clone → 解析元数据 → 注册 → 返回 {skill_name, github_url, source:"search"}
```

无 GLM 余额 / 离线时 fallback：纯关键词搜索 + 按 stars 排序取 top-1。

### MCP 安装

接口同 skill，安装动作为 `npm install` / `pip install` + 把 server 命令写入 `mcp_registry`。**列出已连接的 MCP** 通过在 `mcp_manager` 里维护 active 集合（启动时 spawn 子进程并 ping 健康）。本次交付以 **注册 + 列出 + 可调用** 为底线，热加载到 LangChain Agent 作为加分项。

## 六、目录结构

```
/python/app/{api,core,capabilities,llm,extensions}
/go/internal/{api,core,capabilities,llm,skill,mcp}
/docs/superpowers/specs
```

## 七、TDD 顺序

1. envelope 序列化契约（pytest / go test）
2. capability registry 注册与查找
3. text_summary（带 mock LLM）
4. skill_manager.install URL 模式（用 fixture 仓库）
5. skill_manager.install prompt 模式（mock LLM + mock GitHub）
6. API 端到端

## 八、Docker

每栈一个 Dockerfile，`docker-compose.yml` 同时拉起 Python (8000) + Go (8080)，共享 `.env`。
