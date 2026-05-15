# 测试文档

## 运行方式

### Python 单元测试
```bash
cd python
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -v
```

### Go 单元测试
```bash
cd go
GOTOOLCHAIN=go1.23.0 go test ./tests/...
```

> macOS 25+（Sequoia）需要 Go 1.23 及以上版本。go.mod 里已声明 toolchain。

---

## 测试覆盖

### Python (19 个测试)
| 模块 | 测试 |
|------|------|
| `test_envelope.py` | 成功/失败封装结构、request_id 自动生成 |
| `test_capabilities.py` | 内置 prompt 注册、必填字段校验、模板填充、registry 注册/查找/未找到 |
| `test_skill_manager.py` | GitHub URL 解析、SKILL.md/yaml/README 元数据抽取、URL 安装注册 |
| `test_api.py` | health、capabilities/run 全 case（成功/未找到/缺字段）、capability 列表、skill XOR 校验、skill 列表 |

### Go (8 个测试)
| 文件 | 测试 |
|------|------|
| `envelope_test.go` | Success/Fail envelope 结构、request_id 生成 |
| `registry_test.go` | 注册/查找/列表、active 标记、未找到错误、内置 prompt 注册 |
| `prompt_capability_test.go` | 必填字段校验、模板字段提取（间接） |

---

## 真实接口冒烟（已跑通）

启动 Python 服务后，下列命令均返回 `ok: true`（用真实 GLM coding plan key）：

```bash
# 1. 摘要
curl -X POST http://127.0.0.1:8000/v1/capabilities/run \
  -H "Content-Type: application/json" \
  -d '{"capability":"text_summary","input":{"text":"机器学习是一种人工智能的应用...","max_length":40}}'

# 2. 列出能力
curl http://127.0.0.1:8000/v1/capabilities

# 3. 用 GitHub URL 安装 skill
curl -X POST http://127.0.0.1:8000/v1/skills/install \
  -H "Content-Type: application/json" \
  -d '{"github_url":"https://github.com/octocat/Hello-World"}'

# 4. 调用刚装的 skill (作为 capability)
curl -X POST http://127.0.0.1:8000/v1/capabilities/run \
  -H "Content-Type: application/json" \
  -d '{"capability":"Hello-World","input":{"input":"say hi"}}'

# 5. 列出 skill
curl http://127.0.0.1:8000/v1/skills
```

**结果：**
- ✅ 摘要返回 49s 内拿到 GLM 输出
- ✅ 能力列表含 text_summary + translate（builtin）
- ✅ Hello-World skill 安装 1212ms，结构含 github_url/local_path/source
- ✅ 调用 Hello-World 立即生效，返回 GLM 生成的文本
- ✅ skill 列表 count=1，active 标记动态变化

---

## 启动后自动恢复 skill

服务启动时，`reload_from_disk()` 扫描 `extensions/installed/`，把磁盘上已存在的 skill 重新注册到 capability registry。这样 docker volume 持久化 + 重启容器后历史 skill 不丢失。
