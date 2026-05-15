# API 接口文档

> 服务地址：Python `http://localhost:8000`  ·  Go `http://localhost:8080`
> 两栈接口完全对等，下面示例任选一个端口测试。

## 统一响应封装

**成功：**
```json
{ "ok": true,  "data": {...}, "meta": { "request_id", "capability", "elapsed_ms" } }
```

**失败：**
```json
{ "ok": false, "error": { "code", "message", "details" }, "meta": {...} }
```

错误码：`CAPABILITY_NOT_FOUND` · `INVALID_INPUT` · `LLM_ERROR` · `SKILL_INSTALL_FAILED` · `MCP_INSTALL_FAILED` · `INTERNAL_ERROR`

---

## 1. 能力调用

### `POST /v1/capabilities/run`

入参：
| 字段 | 类型 | 说明 |
|------|------|------|
| `capability` | string | capability 名（内置或动态安装） |
| `input` | object | 该 capability 的入参 |
| `request_id` | string? | 可选；缺省自动生成 |

**示例 1：摘要**
```bash
curl -X POST http://localhost:8000/v1/capabilities/run \
  -H "Content-Type: application/json" \
  -d '{
    "capability": "text_summary",
    "input": {"text": "机器学习是一种人工智能的应用...", "max_length": 50},
    "request_id": "demo-1"
  }'
```

**示例 2：翻译**
```bash
curl -X POST http://localhost:8000/v1/capabilities/run \
  -H "Content-Type: application/json" \
  -d '{"capability":"translate","input":{"text":"你好世界","target_lang":"English"}}'
```

**示例 3：调用动态安装的 skill**（用 skill 名直接作为 capability）
```bash
curl -X POST http://localhost:8000/v1/capabilities/run \
  -H "Content-Type: application/json" \
  -d '{"capability":"Hello-World","input":{"input":"say hi"}}'
```

### `GET /v1/capabilities`

列出所有 capability（内置 + 来自 skill）。响应包含 `source`（`builtin` / `skill:<name>`）与 `active` 标志。

---

## 2. 动态 Skill 扩展

### `GET /v1/skills`

列出**已安装** skill 与**当前正在使用**的 skill（最近被调用过即为 active）。

```json
{
  "ok": true,
  "data": {
    "installed": [{"name":"Hello-World", "github_url":"...", "description":"...", "local_path":"...", "source":"direct_url"}],
    "active": ["Hello-World"],
    "count": 1
  }
}
```

### `POST /v1/skills/install`

两种模式（互斥）：

**A. 直接 GitHub URL：**
```bash
curl -X POST http://localhost:8000/v1/skills/install \
  -H "Content-Type: application/json" \
  -d '{"github_url":"https://github.com/octocat/Hello-World"}'
```

**B. 用 prompt 让服务端 agent 自主搜索 + 安装：**
```bash
curl -X POST http://localhost:8000/v1/skills/install \
  -H "Content-Type: application/json" \
  -d '{"prompt":"我需要一个能做文本情感分析的工具"}'
```

服务端流程：
1. 用 GLM 把 prompt 转成 GitHub 搜索关键词
2. 调 GitHub `/search/repositories`
3. 让 GLM 在结果里挑最匹配的仓库
4. `git clone` 到 `extensions/installed/<repo>`
5. 解析 `SKILL.md` / `skill.yaml` / `README.md` 元数据
6. 注册为 capability，**立即可被 `/v1/capabilities/run` 调用**
7. 返回安装结果（含被选中的 GitHub 地址）

> 元数据格式参考：
> - [Anthropic Skills](https://github.com/anthropics/skills) — `SKILL.md` YAML frontmatter
> - [LangChain Skills (deepagents)](https://github.com/langchain-ai/langchain-skills) — 与 SKILL.md 兼容

---

## 3. MCP Server 扩展

### `GET /v1/mcp/servers`
列出已安装 + 已激活的 MCP server。

### `POST /v1/mcp/install`
入参格式同 `/v1/skills/install`。注册 MCP server 的启动命令到内存，等待 activate。

### `POST /v1/mcp/{name}/activate`
标记某个 MCP server 为 active（生产里这里会 spawn 子进程通过 stdio 与之通信；本次交付以"注册 + 列表"为底线，留出 spawn 钩子）。

---

## 4. LangChain Agent 入口（Python 独有）

### `POST /v1/agent/chat`

用 LangChain 的 `create_tool_calling_agent` 跑一个调度型 agent，把当前 registry 里所有 capability（含动态 skill）**自动包装成 `StructuredTool`** 给 agent 用。

```bash
curl -X POST http://localhost:8000/v1/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"把这段话总结成20字：今天北京天气晴朗适合郊游"}'
```

> 这是回答「LangChain 如何使用这些 skill」的官方解法：
> `langchain_core.tools.StructuredTool.from_function` 把任意可调用包装成 LangChain Tool。
> 装新 skill 后无需重启 — 下一次 `/v1/agent/chat` 请求会重新构建 tool 列表。

---

## 5. 健康检查

`GET /health` 返回 `{"ok": true, "service": "python" | "go"}`。

---

## 6. OpenAPI 文档

Python 版自带 Swagger UI：访问 `http://localhost:8000/docs`。
