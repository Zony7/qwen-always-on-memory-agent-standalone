# Qwen Always-On Memory Agent 使用文档

## 1. 适合谁用

这个项目适合这几类场景：

- 个人知识记录
- 项目长期上下文沉淀
- AI Agent 的外挂记忆层
- 研究笔记和产品想法沉淀
- 小团队内部的轻量长期 memory service

如果你的目标是：

- 先低成本跑起来
- 先验证“常驻记忆”这件事有没有价值

那这套实现是合适的。

## 2. 环境要求

建议环境：

- Python 3.9+
- macOS / Linux 都可以
- 需要一个可用的阿里云百炼 API Key

当前已经验证过：

- Python 3.9 虚拟环境可运行
- FastAPI 可启动
- Streamlit 可启动

## 3. 安装步骤

项目目录：

- [/Users/zonyyueli/generative-ai/qwen-always-on-memory-agent](/Users/zonyyueli/generative-ai/qwen-always-on-memory-agent)

安装：

```bash
cd /Users/zonyyueli/generative-ai/qwen-always-on-memory-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 4. 环境变量配置

示例文件：

- [.env.example](/Users/zonyyueli/generative-ai/qwen-always-on-memory-agent/.env.example)

推荐做法：

```bash
cp .env.example .env
```

然后配置至少这两个：

```bash
MEMORY_API_KEY=你的百炼API Key
MEMORY_MODEL=qwen-plus
```

常用完整配置：

```bash
MEMORY_API_KEY=你的百炼API Key
MEMORY_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
MEMORY_MODEL=qwen-plus
MEMORY_VISION_MODEL=qwen3-vl-plus
MEMORY_DB_PATH=./data/memory.db
MEMORY_INBOX_DIR=./inbox
MEMORY_HOST=0.0.0.0
MEMORY_PORT=8890
MEMORY_CONSOLIDATE_INTERVAL_MINUTES=30
MEMORY_WATCHER_POLL_SECONDS=5
MEMORY_MAX_TEXT_CHARS=20000
MEMORY_MAX_QUERY_MEMORIES=60
MEMORY_MAX_CONSOLIDATION_BATCH=12
```

## 5. 启动后端服务

方式一：

```bash
python -m memory_agent
```

方式二：

```bash
uvicorn memory_agent.api:app --host 0.0.0.0 --port 8890
```

启动后可访问：

- `GET http://localhost:8890/health`
- `GET http://localhost:8890/status`

## 6. 启动 Dashboard

先确保后端已经启动，再执行：

```bash
streamlit run dashboard.py
```

默认地址通常是：

- `http://localhost:8501`

如果后端不在默认地址：

```bash
MEMORY_AGENT_URL=http://localhost:8890 streamlit run dashboard.py
```

## 7. 目录说明

### `memory_agent/`

后端核心代码：

- [api.py](/Users/zonyyueli/generative-ai/qwen-always-on-memory-agent/memory_agent/api.py)
- [service.py](/Users/zonyyueli/generative-ai/qwen-always-on-memory-agent/memory_agent/service.py)
- [db.py](/Users/zonyyueli/generative-ai/qwen-always-on-memory-agent/memory_agent/db.py)
- [watcher.py](/Users/zonyyueli/generative-ai/qwen-always-on-memory-agent/memory_agent/watcher.py)

### `inbox/`

把文件放到这里，后台 watcher 会自动轮询并摄取。

### `data/memory.db`

SQLite 数据库文件。

### `dashboard.py`

Streamlit UI。

## 8. Dashboard 怎么用

Dashboard 分三块：

### `Ingest`

可以做两件事：

- 直接输入文本
- 上传文件到 `inbox/`

适合：

- 粘贴会议纪要
- 粘贴研究笔记
- 录入产品想法
- 上传 PDF
- 上传图片

### `Query`

直接输入问题即可。

例如：

- 我最近记录了哪些和 AI Agent 相关的内容？
- 最近有哪些高优先级信息？
- 我有哪些关于记忆系统的想法？

### `Memory Bank`

可以查看：

- 每条 memory 的 summary
- entities
- topics
- importance
- 是否 consolidated
- raw text

并支持：

- 删除单条 memory

Sidebar 还支持：

- Refresh
- Run Consolidation
- Clear All Memories

## 9. API 使用方式

### 9.1 健康检查

```bash
curl http://localhost:8890/health
```

示例响应：

```json
{"status":"ok"}
```

### 9.2 查看状态

```bash
curl http://localhost:8890/status
```

示例响应：

```json
{
  "total_memories": 3,
  "unconsolidated": 1,
  "consolidations": 1,
  "processed_files": 2
}
```

### 9.3 摄取文本

```bash
curl -X POST http://localhost:8890/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Anthropic reports 62% of Claude usage is code-related.",
    "source": "news-note"
  }'
```

返回里会包含：

- `status`
- `memory`

### 9.4 摄取指定文件

```bash
curl -X POST http://localhost:8890/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "file_path": "./inbox/report.pdf"
  }'
```

更常见的用法仍然是：

- 直接把文件放进 `inbox/`
- watcher 自动摄取

### 9.5 查询

```bash
curl -X POST http://localhost:8890/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "我最近关于 AI Agent 和记忆系统记录了什么？"
  }'
```

### 9.6 手动 consolidation

```bash
curl -X POST http://localhost:8890/consolidate
```

如果未 consolidation 的 memory 不足 2 条，会返回跳过。

### 9.7 删除一条 memory

```bash
curl -X DELETE http://localhost:8890/memories/1
```

### 9.8 清空所有记忆

```bash
curl -X POST http://localhost:8890/clear
```

这个操作会：

- 清空数据库中的 memories
- 清空 consolidations
- 清空 processed_files
- 删除 `inbox/` 里的普通文件

## 10. 支持的文件类型

当前已实现：

- 文本：`.txt`, `.md`, `.json`, `.csv`, `.log`, `.xml`, `.yaml`, `.yml`
- 图片：`.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`, `.bmp`
- 文档：`.pdf`

当前未实现：

- 音频
- 视频

这不是配置问题，而是当前版本暂未做。

## 11. 常见使用流程

### 流程一：个人知识助手

1. 启动后端
2. 启动 Dashboard
3. 每天把笔记、文章摘要、会议纪要贴进去
4. 定期点一次 `Run Consolidation`
5. 在 Query 页提问

### 流程二：项目上下文沉淀

1. 把需求文档、设计思路、评审结论保存成文本或 PDF
2. 扔进 `inbox/`
3. 让系统自动摄取
4. 后面直接问：
   - 我们之前为什么做这个设计？
   - 最近哪些需求有共同主题？

### 流程三：做 Agent 的外挂记忆服务

你可以让别的 Agent 或脚本直接调这个 HTTP API：

- 新信息来了就 `POST /ingest`
- 需要长期上下文时就 `POST /query`

## 12. 数据库存储说明

数据库文件默认是：

- [memory.db](/Users/zonyyueli/generative-ai/qwen-always-on-memory-agent/data/memory.db)

主要表：

- `memories`
- `consolidations`
- `processed_files`

这里要注意：

- `memory.db` 不建议直接提交到 Git
- 开源时应继续保持在 `.gitignore`

## 13. 故障排查

### 问题 1：启动时报 `MEMORY_API_KEY is required`

原因：

- 没有设置百炼 key

处理：

```bash
export MEMORY_API_KEY=你的key
```

或者写到 `.env`。

### 问题 2：Dashboard 报 agent not reachable

原因通常是：

- 后端没启动
- Dashboard 指向了错误端口

检查：

```bash
curl http://localhost:8890/health
```

### 问题 3：文件放进 inbox 没反应

检查：

- 后端是否还在运行
- 文件扩展名是否受支持
- 文件是否已经被处理过

### 问题 4：重复输入没有新建 memory

这是正常行为。

因为系统做了 `content_hash` 去重。

### 问题 5：图片能处理，但音频 / 视频不行

这是当前版本能力边界，不是你配置错了。

## 14. 建议的开源补充项

如果你准备正式开源，建议后续补上：

- `LICENSE`
- `Dockerfile`
- `Makefile`
- `tests/`
- `GitHub Actions`
- `CHANGELOG`

目前这套项目已经能运行，但还可以进一步工程化。
