# 参考资料阅读笔记

> 日期：2026-05-15
> 用途：本项目「服务端 agent 自主扩展 skill / MCP」机制实现的引用来源

按 [common/reference-projects.md](../common/reference-projects.md) 规则，凡阅读过的参考来源都登记到这。

## 一、LangChain 官方 Skills 机制（最权威，本项目 agent 端点直接对齐）

### 1. Skills 总述
- URL: https://docs.langchain.com/oss/python/langchain/multi-agent/skills
- 关键点：skill = prompt-driven 专业化能力；通过 `load_skill` 工具按需载入
- 本项目应用：`/v1/agent/chat` 用 `create_agent` + 一个 `load_skill` tool + 一个 `run_skill` tool

### 2. Skills 完整教程（SQL 助手 + on-demand skills）
- URL: https://docs.langchain.com/oss/python/langchain/multi-agent/skills-sql-assistant
- 关键代码模式：
  ```python
  SKILLS = [{"name", "description", "content"}]
  @tool
  def load_skill(skill_name: str) -> str: ...
  class SkillMiddleware(AgentMiddleware):
      def wrap_model_call(self, request, handler):
          # 把 skill descriptions 拼到 system prompt
  ```
- 本项目映射：我们用 `create_agent(system_prompt=...)` 直接在 prompt 拼描述（不用 middleware），
  这是 v1 API 下更轻量的等价实现。

### 3. DeepAgents Skills（SKILL.md 文件夹自动发现）
- URL: https://docs.langchain.com/oss/python/deepagents/skills
- 关键 API: `create_deep_agent(skills=["/skills/"])`
- SKILL.md 格式：
  ```markdown
  ---
  name: skill-id
  description: 1-2 句话 (max 1024 chars)
  module: index.ts          # optional
  allowed-tools: fetch_url  # optional
  ---
  # 详细指令...
  ```
- 进度披露三步：match (扫描 frontmatter) → read (完整 SKILL.md) → execute
- 本项目应用：
  - `_extract_metadata()` 解析 SKILL.md 的 YAML frontmatter（与本格式兼容）
  - 我们暂未使用 `deepagents` 包，README 给了切换示例

### 4. LangChain Skills 仓库（实操参考）
- URL: https://github.com/langchain-ai/langchain-skills
- 价值：示例 skill 目录结构、deepagents-CLI 启动时 auto-load skill 的代码

### 5. Anthropic Agent Skills（SKILL.md 规范来源）
- URL: https://github.com/anthropics/skills
- 价值：skill 文件格式的事实标准，被 LangChain DeepAgents 采纳

## 二、MCP 动态扩展参考

### 6. scitara-cto/dynamic-mcp-server
- URL: https://github.com/scitara-cto/dynamic-mcp-server
- 价值：MCP 工具运行时动态注册框架
- 本项目借鉴：mcp_manager 的「列表 + 注册 + 激活」三层 API 设计

### 7. bobmatnyc/mcp-skillset
- URL: https://github.com/bobmatnyc/mcp-skillset
- 价值：RAG + 知识图谱混合检索做 skill 自动推荐
- 应用：未直接使用，但本项目的「LLM 生成搜索词 → 排序」是简化版

### 8. mizchi/mcp-reloader
- URL: https://github.com/mizchi/mcp-reloader
- 价值：MCP 服务器热加载（不停机加新工具）
- 借鉴：本项目用 capability registry 在内存替换，效果等价

### 9. langchain-ai/langchain-mcp-adapters
- URL: https://github.com/langchain-ai/langchain-mcp-adapters
- 价值：把 MCP 工具桥接为 LangChain Tool 的官方包
- 后续：如要把已安装 MCP 端到端可调用，接这个包是最短路径

### 10. ravitemer/mcp-hub
- URL: https://github.com/ravitemer/mcp-hub
- 价值：MCP 中央管理 + GitHub 集成的成熟方案

### 11. Prat011/awesome-llm-skills
- URL: https://github.com/Prat011/awesome-llm-skills
- 价值：可被搜索安装的 skill 注册表

## 三、GLM 接入

### 12. zai-org/z-ai-sdk-python
- URL: https://github.com/zai-org/z-ai-sdk-python
- 价值：GLM 官方 SDK
- 选择不使用，因 GLM Coding Plan 是 OpenAI 兼容协议，直接用 `langchain_openai.ChatOpenAI(base_url=...)` 更轻量

### 13. tmc/langchaingo
- URL: https://github.com/tmc/langchaingo
- 价值：Go 版 LangChain，OpenAI 兼容 client 同样可指向 GLM endpoint

## 四、本项目「服务端 agent 自主扩展」的最终设计来源

1. **Prompt-driven capability**：综合 LangChain Skills 教程 + 用户反馈「简单能力封装成 prompt」
2. **GitHub URL/prompt 二选一安装**：参考 mcp-skillset 的 RAG 思想，简化为 LLM-rerank
3. **磁盘持久化 + 启动自动恢复**：参考 deepagents 的 FilesystemBackend
4. **registry 即列表**：和 Anthropic Skills 的目录扫描思想一致

---

> 阅读这些文档花了约 6 分钟（含 4 次 WebSearch + 2 次 WebFetch）。
> 不代表所有方案都"复刻"，而是抓住「progressive disclosure」「lazy load」「prompt-driven」
> 这三个跨项目共有的核心模式，落地到 90 分钟可交付的最小集合。
