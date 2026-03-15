# Qwen Always-On Memory Agent 原理分析

## 1. 这个项目到底在做什么

这个项目不是一个普通聊天机器人，也不是一个传统 RAG demo。

它要解决的是一个更具体的问题：

- 普通对话式 Agent 会“失忆”
- 用户给过的信息，下一次对话往往不在上下文里
- 即使接了 RAG，系统通常也只是“检索”，不会“主动整理”

所以这套系统的目标是做一个“常驻记忆层”：

- 信息进入系统后，不只是存起来
- 系统会把它结构化
- 系统会在后台周期性整理和连接这些记忆
- 用户查询时，不是直接搜原文，而是结合结构化记忆和 consolidation 结果回答

一句话说，核心思想是：

> 把记忆当成一个持续运行的后台系统，而不是一次对话里的临时 prompt。

## 2. 总体架构

整体可以拆成 6 个模块：

1. `MemoryDB`
2. `LLMClient`
3. `MemoryService`
4. `watch_inbox`
5. `consolidation_loop`
6. `FastAPI / Streamlit`

职责划分如下：

### `MemoryDB`

负责持久化：

- `memories`
- `consolidations`
- `processed_files`

它不关心模型，不关心 UI，只负责：

- 建表
- 插入
- 查询
- 删除
- 统计
- 标记已处理文件

### `LLMClient`

负责和百炼 OpenAI 兼容接口通信。

当前有 4 个核心动作：

- `structured_extract`
- `describe_image`
- `consolidate`
- `answer`

也就是说，模型并不直接控制数据库。模型只负责“理解”和“生成结构化结果”，真正的状态变更都在代码侧完成。

这是一个很重要的工程取舍，因为它比“让模型自己 tool call 一切”更稳定、更好调试。

### `MemoryService`

这是业务编排核心。

它做三类事情：

- 把输入转成结构化记忆
- 把多条记忆整理成 consolidation
- 把记忆和 consolidation 打包给模型回答问题

它相当于把原始 Gemini 项目里的 orchestrator + 三个子 agent 的职责，改成了更直接的 Python service orchestration。

### `watch_inbox`

后台轮询 `inbox/`：

- 发现新文件
- 判断文件类型
- 调用 `ingest_file`

### `consolidation_loop`

后台定时任务：

- 每隔固定分钟数运行一次
- 检查是否有足够的未 consolidation 记忆
- 如果有，就调用 `consolidate`

### `FastAPI / Streamlit`

- `FastAPI` 提供可编程接口
- `Streamlit` 提供人工交互界面

## 3. 数据流是怎么跑的

### 3.1 文本摄取

用户通过 API 或 Dashboard 输入一段文本。

流程：

1. `MemoryService.ingest_text()` 收到原始文本
2. 做空文本校验
3. 对文本做标准化后计算 `content_hash`
4. 用 `content_hash` 查重
5. 若不重复，调用 `LLMClient.structured_extract()`
6. 模型输出：
   - `summary`
   - `entities`
   - `topics`
   - `importance`
7. 代码把这些字段写入 `memories`

这个设计的关键点在于：

- 原文保留
- 摘要单独保存
- 标签单独保存
- 重要性单独保存

因此后面查询和 consolidation 时，不需要每次都把整段原文重新丢给模型。

### 3.2 文件摄取

文件摄取和文本摄取的区别在于，它先做文件级解析：

- 文本类文件：直接读文本
- `PDF`：用 `pypdf` 抽取文本
- 图片：走视觉模型，让模型输出图像描述

然后再进入记忆存储流程。

这里的设计思路是：

- 文件只是输入形式
- 真正落库时，最终都变成统一 memory schema

这样后续 query / consolidation 都不需要区分“这条记忆来自文本还是图片”。

## 4. 为什么要做 `content_hash`

这是一层非常重要的工程补丁。

原始 Gemini 版本主要按文件路径记录已处理文件，这有两个问题：

- 同样内容换个文件名，还是会重复摄取
- API 文本输入也没有天然去重

当前实现里加了 `content_hash`：

- 文本：对标准化后的文本做 hash
- 文件：对字节流做 hash

这样可以做到：

- 同一段文本重复输入，只保存一次
- 同一个文件重复处理，只保存一次

这是“记忆系统”非常需要的能力，否则长期运行后库里会充满重复内容。

## 5. consolidation 的原理

这是这个项目最像“记忆系统”的部分。

一般的知识系统在存储后就结束了：

- 存档
- 检索
- 回答

但这里多了一层后台 consolidation：

1. 读出最近一批未 consolidation 的 memories
2. 只给模型摘要、实体、主题、重要性和时间
3. 让模型输出：
   - 一段跨记忆汇总 `summary`
   - 一个更高层的 `insight`
   - 多条 `connections`
4. 代码把 consolidation 存进单独表
5. 代码把这些 memory 标记成 `consolidated=1`
6. 代码把关系回写到 `memories.connections`

这样做的价值不是“压缩内容”，而是“显式建立联系”。

举个例子：

- Memory 1: AI Agent 在生产环境增长很快
- Memory 2: 成本优化是下一季度重点
- Memory 3: LLM memory architecture 有缺口

consolidation 后，系统可能得出：

- 成本优化是 AI Agent 大规模落地的前提
- 长期记忆是 Agent 可靠性的重要缺口

这个 insight 并不是原文里直接写出来的，而是跨记忆推出来的。

## 6. query 的原理

查询不是直接“全文检索 -> 拼接回答”。

当前流程是：

1. 取最近一批 memories
2. 取 recent consolidations
3. 把 `question + memories + consolidations` 一起给模型
4. 明确约束模型：
   - 只能基于给定内容回答
   - 优先给结论
   - 用 `[Memory X]` 引用来源

这和普通聊天模型的区别在于：

- 它不是开放式聊天
- 它是基于内部 memory store 的受限式回答

优点：

- 引用更清楚
- 答案更可追踪
- 不容易把外部知识混进来

局限：

- 目前还没有更精细的 retrieval 层
- 数据量大后，recent-only 的策略会变弱

## 7. 为什么这里没有向量库

这是刻意选择，不是遗漏。

因为项目当前要解决的是：

- 小中规模长期记忆
- 极简部署
- 开箱即跑

如果一开始就上：

- embedding
- vector db
- reranker
- graph db

那复杂度会迅速上升。

现在这套方案的哲学是：

1. 先用结构化记忆把系统跑起来
2. 先让 consolidation 发挥价值
3. 当数据量真的增大时，再考虑加 retrieval

这比一开始就做重型架构更务实。

## 8. 为什么不用 ADK，而是直接用 Service Layer

因为你现在要的是：

- Python 实现
- 基于百炼 / Qwen
- 后续准备开源

这种场景下，直接写代码编排比依赖一个特定厂商的 Agent 框架更合适。

优点：

- 更容易读
- 更容易调试
- 更容易测试
- 更容易替换模型厂商
- 更适合开源维护

这也是为什么当前实现里：

- ingest、consolidate、query 都是普通 Python 方法
- LLM 只是一个能力提供者，不是系统控制器

## 9. 这套实现现在的优点

### 优点 1：部署简单

- SQLite
- FastAPI
- Streamlit
- 百炼 OpenAI 兼容接口

没有额外基础设施依赖。

### 优点 2：数据结构清晰

核心结构已经够支撑长期演进：

- `raw_text`
- `summary`
- `entities`
- `topics`
- `importance`
- `connections`

### 优点 3：去重比原始版本更可靠

引入了 `content_hash`，比单纯按文件路径处理更合理。

### 优点 4：模型输出被约束成 JSON

这比开放自然语言输出更稳定。

## 10. 当前实现的风险和边界

### 风险 1：query 还没有真正的候选召回层

现在主要靠 recent memories。

当记忆规模增长时，应该引入：

- SQLite FTS
- 关键词召回
- 轻量 embedding 检索

至少要有一个。

### 风险 2：consolidation 是批次式，不是图增量式

现在更像“批处理总结”。

后面如果要更强，可以把 `connections` 单独建表，做更规范的关系管理。

### 风险 3：图片支持有，音频 / 视频暂未实现

这是当前版本的明确边界，不是 bug。

### 风险 4：模型稳定性仍然受 prompt 影响

虽然已经做了 JSON 约束，但：

- entities 命名风格
- topics 粒度
- importance 标尺

仍然会有波动。

## 11. 当前版本是否“没问题”

严格来说，任何这种 LLM 系统都不能说“绝对没问题”。

更准确的说法应该是：

- 核心流程已经跑通
- 关键功能已经实际验证
- 当前已知边界是明确的
- 目前没有发现阻断性代码错误

这和“理论上应该能跑”不是一回事。

我已经对这套代码做过两类验证：

### 1. 本地逻辑 smoke test

覆盖：

- ingest
- duplicate detection
- consolidate
- query
- clear

### 2. 真实百炼接口端到端验证

我实际运行过：

- 启动 FastAPI 服务
- 用你提供的标准百炼 key 调用 Qwen
- 执行 ingest
- 执行 query
- 启动 Streamlit Dashboard

也就是说，它不是没跑过的“样板代码”。

## 12. 后续最值得继续做的方向

如果你要把它做成更强的开源项目，优先级我建议是：

1. 加 retrieval 层
2. 增加 connections 独立表
3. 增加 tests 和 CI
4. 增加 Dockerfile
5. 增加导出 / 导入能力
6. 增加音频 / 视频处理流水线

目前这个版本已经适合作为一个明确可运行的开源起点，但还不是最终形态。
