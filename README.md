# AI 能力统一调用服务（Python + Go 双栈）

> 90 分钟交付的 Tech Assignment 项目。FastAPI + Gin 两套对等实现，挂 GLM-4.6 (Coding Plan)，
> 支持服务端 agent 通过 GitHub URL 或自然语言提示词**自主扩展自己的 skill 与 MCP 能力**。

---

## 🎯 实现的功能（一图看清）

| 模块 | Python 8000 | Go 8080 |
|------|-------------|---------|
| `POST /v1/capabilities/run` ✅ 入口（PRD 要求） | ✅ | ✅ |
| 内置 `text_summary` capability ✅ PRD 必做 | ✅ | ✅ |
| 内置 `translate` capability（加分项二个能力） | ✅ | ✅ |
| 接真实 GLM Coding Plan（加分项真实模型） | ✅ | ✅ |
| 统一 envelope 响应 + `elapsed_ms` + 错误码 | ✅ | ✅ |
| TDD 单元测试 | 19 个 | 8 个 |
| 访问日志中间件 | ✅ | ✅ |
| `GET /v1/skills` 列出已安装 + 当前在用 skill | ✅ | ✅ |
| `POST /v1/skills/install` (GitHub URL 模式) | ✅ | ✅ |
| `POST /v1/skills/install` (prompt 模式，LLM 自主搜索 GitHub + 安装) | ✅ | ✅ |
| 启动时扫描扩展目录自动恢复 skill | ✅ | (Python 实现，Go 留出钩子) |
| skill 安装后立即注册到 capability registry，零重启 | ✅ | ✅ |
| `GET /v1/mcp/servers`、`POST /v1/mcp/install`、`/activate` | ✅ | ✅ |
| `POST /v1/agent/chat` LangChain agent（progressive disclosure 模式） | ✅ | — |
| Dockerfile + docker-compose 双栈编排 | ✅ | ✅ |
| 接口文档 + 测试文档 | [docs/api.md](docs/api.md) · [docs/testing.md](docs/testing.md) |

---

## 🚀 快速开始

### 方式 A：docker compose（一键起两套）

```bash
cp .env.example .env       # 填入你的 GLM_API_KEY
docker compose up --build
```

启动后：
- Python: http://localhost:8000  (Swagger: /docs)
- Go: http://localhost:8080

### 方式 B：本地运行

**Python**
```bash
cd python
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/uvicorn app.main:app --port 8000 --reload
```

**Go**（macOS 25+ 需要 Go 1.23）
```bash
cd go
GOTOOLCHAIN=go1.23.0 go run ./cmd/server
```

---

## 🧪 接口测试

### 1. 调内置 `text_summary`

```bash
curl -X POST http://localhost:8000/v1/capabilities/run \
  -H "Content-Type: application/json" \
  -d '{
    "capability": "text_summary",
    "input": {"text": "机器学习是一种人工智能的应用...", "max_length": 50},
    "request_id": "demo-1"
  }'
```

### 2. 自主扩展 skill（重点功能）

**A. 给个 GitHub URL：**
```bash
curl -X POST http://localhost:8000/v1/skills/install \
  -H "Content-Type: application/json" \
  -d '{"github_url":"https://github.com/octocat/Hello-World"}'
```

**B. 给个 prompt，让服务自主搜索并安装：**
```bash
curl -X POST http://localhost:8000/v1/skills/install \
  -H "Content-Type: application/json" \
  -d '{"prompt":"我需要一个能做文本情感分析的工具"}'
```

返回里会带 `github_url` 字段 — 表明 agent 自己挑了哪个仓库装上了。

**C. 列出所有 skill（含 active 状态）：**
```bash
curl http://localhost:8000/v1/skills
```

**D. 直接把刚装的 skill 当 capability 调用：**
```bash
curl -X POST http://localhost:8000/v1/capabilities/run \
  -H "Content-Type: application/json" \
  -d '{"capability":"Hello-World","input":{"input":"say hi"}}'
```

### 3. LangChain Agent 入口

```bash
curl -X POST http://localhost:8000/v1/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"把这段话总结成20字：今天北京天气晴朗适合郊游"}'
```

完整接口请见 [docs/api.md](docs/api.md)。

---

## 🏗️ 架构

```
┌──────────────────┐   ┌──────────────────┐
│  Python (FastAPI) │   │   Go (Gin)        │   ← 两套对等实现
│  + LangChain      │   │   + langchaingo   │
└────────┬─────────┘   └────────┬─────────┘
         │   /v1/capabilities/run         │
         │   /v1/skills/*                 │
         │   /v1/mcp/*                    │
         │   /v1/agent/chat (Python)      │
         ▼                                ▼
   ┌────────────────────────────────────────┐
   │  Capability Registry (内存单例)         │
   │  ┌──────────┬──────────┬──────────┐   │
   │  │ builtin  │ skill:*  │ skill:*  │   │
   │  └──────────┴──────────┴──────────┘   │
   └────────────────┬───────────────────────┘
                    │
                    ▼
              ┌───────────┐
              │  GLM-4.6  │  Coding Plan
              └───────────┘
```

**关键设计**：内置能力和动态 skill 共用同一个 `PromptCapability` 类，"传不同 prompt = 不同能力"——
新增能力 = 加一条配置，不写新类（用户在过程中反馈："其实这些比较简单的你直接封装成 prompt 也行"，本设计采纳此意见）。

---

## 🧠 「服务端 agent 自主扩展能力」是怎么做到的

**Prompt 模式** 完整流程：

```
用户 prompt
  ↓ LLM 生成 GitHub 搜索关键词
GitHub /search/repositories
  ↓ 把 top-10 仓库 (name/desc/stars) 喂给 LLM
LLM 在候选里挑最匹配的 ↓
git clone → 解析 SKILL.md / skill.yaml / README → 注册到 capability registry
  ↓
立即可被 /v1/capabilities/run 调用，无需重启
```

**LLM 失败 fallback**：关键词用正则提取，仓库选择按 stars 降序取第一。

**持久化与启动恢复**：
- 装的 skill 落地到 `extensions/installed/<repo>`
- docker volume 持久化
- 启动时 `reload_from_disk()` 扫描该目录，把历史装过的 skill 全部重新注册

---

## 📚 LangChain Skills 模式对齐

我们的 agent 端点遵循 LangChain 官方的 **progressive disclosure** 模式：

| LangChain 概念 | 本项目映射 |
|---------------|-----------|
| Skill `description`（始终在 system prompt） | capability registry 里每条的 description |
| Skill `content`（按需载入） | capability 自己的 system prompt |
| `load_skill` tool | `/v1/agent/chat` 里同名工具，按 skill_name 取全文 |
| `run_skill` / capability 执行 | `/v1/agent/chat` 里 `run_skill(name, input)` 工具 |
| 在 `create_deep_agent(skills=...)` 注入 | 我们每次请求构建 tool 列表，自动包含动态 skill |

参考文档（按权威性排序）：

1. **LangChain Skills 总述** — https://docs.langchain.com/oss/python/langchain/multi-agent/skills
2. **LangChain Skills 完整教程（SQL 助手 + on-demand skills）** — https://docs.langchain.com/oss/python/langchain/multi-agent/skills-sql-assistant
3. **DeepAgents Skills（SKILL.md 文件夹自动发现）** — https://docs.langchain.com/oss/python/deepagents/skills
4. **LangChain Skills 仓库** — https://github.com/langchain-ai/langchain-skills
5. **Anthropic Agent Skills（SKILL.md frontmatter 规范）** — https://github.com/anthropics/skills

如需更强的 SKILL.md 自动发现（含 `module`、`allowed-tools`、子目录脚本），可直接用 `deepagents` 包替换我们的 `/v1/agent/chat`：

```python
from deepagents import create_deep_agent
agent = create_deep_agent(model=llm, skills=["./python/app/extensions/installed/"])
```

---

## 🔍 服务端动态扩展机制 — GitHub 参考项目

| 项目 | 价值 |
|------|------|
| [scitara-cto/dynamic-mcp-server](https://github.com/scitara-cto/dynamic-mcp-server) | MCP 工具运行时动态注册框架 |
| [bobmatnyc/mcp-skillset](https://github.com/bobmatnyc/mcp-skillset) | RAG 驱动的 skill 自动发现 |
| [mizchi/mcp-reloader](https://github.com/mizchi/mcp-reloader) | MCP 热加载（动态加载工具） |
| [langchain-ai/langchain-mcp-adapters](https://github.com/langchain-ai/langchain-mcp-adapters) | LangChain ⇄ MCP 桥 |
| [ravitemer/mcp-hub](https://github.com/ravitemer/mcp-hub) | MCP 中央管理 + GitHub 集成 |
| [Prat011/awesome-llm-skills](https://github.com/Prat011/awesome-llm-skills) | Skill 注册表/索引 |

---

## 📐 目录结构

```
ai-capability-service/
├── python/                            # FastAPI + LangChain + GLM
│   ├── app/
│   │   ├── main.py                   # 入口（注册路由、启动 reload_from_disk）
│   │   ├── api/                      # capabilities / skills / mcp / agent
│   │   ├── core/                     # envelope, errors, config, capability_registry, skill_manager, mcp_manager
│   │   ├── capabilities/base.py      # PromptCapability + BUILTIN_PROMPTS
│   │   ├── llm/glm.py                # GLM 调用封装
│   │   └── extensions/installed/     # 动态安装的 skill 落地处
│   ├── tests/                        # pytest（19 个用例）
│   ├── pyproject.toml
│   └── Dockerfile
│
├── go/                                # Gin + LangChainGo + GLM
│   ├── cmd/server/main.go
│   ├── internal/
│   │   ├── api/                      # capabilities / skills / mcp 路由
│   │   ├── core/                     # envelope / config / errors / registry
│   │   ├── capabilities/prompts.go   # PromptCapability + BuiltinPrompts
│   │   ├── llm/glm.go                # GLM via langchaingo
│   │   ├── skill/manager.go          # 动态 skill 安装
│   │   └── mcp/manager.go            # MCP server 管理
│   ├── tests/                        # go test（8 个用例）
│   ├── go.mod
│   └── Dockerfile
│
├── docker-compose.yml
├── docs/
│   ├── api.md                        # 接口文档（含 curl 示例）
│   ├── testing.md                    # 测试文档
│   └── superpowers/specs/            # 设计文档
├── .env.example                      # GLM_API_KEY 占位
└── README.md                         # 本文件
```

---

## ⚙️ 环境变量

| 变量 | 说明 |
|------|------|
| `GLM_API_KEY` | 智谱 Coding Plan API key（必填） |
| `GLM_BASE_URL` | 缺省 `https://open.bigmodel.cn/api/coding/paas/v4` |
| `GLM_MODEL` | 缺省 `glm-4.6` |
| `GITHUB_TOKEN` | 可选；无 token 时匿名搜索 60/h |
| `PYTHON_PORT` / `GO_PORT` | 端口，默认 8000 / 8080 |

---

## 🔒 安全注意

- `.env` 已加入 `.gitignore`，**不会**进 git。
- 动态 skill 不执行其代码，只读其元数据，作为 prompt 注入 — 防止任意代码执行。
- skill 装到固定目录 `extensions/installed/<repo>`，docker 里挂到 volume 持久化。

---

## 🤝 反馈采纳记录

在 90 分钟交付过程中，已采纳以下用户反馈：
- 简单能力用统一 prompt 模板封装（`PromptCapability`），不为每个能力写单独类
- skill 名直接作为 capability 名调用（无需"安装为 tool"的二步）
- 启动时自动扫描扩展目录恢复 skill；下载新 skill 后立即刷新 registry
- 用 LangChain 官方的 progressive disclosure 模式实现 agent（不自己造轮子）
- 不用 stream，直接 await — 简化实现
- `.env` 不入 git
- 接口文档 / 测试文档分离写
