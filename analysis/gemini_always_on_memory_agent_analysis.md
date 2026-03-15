# Gemini `always-on-memory-agent` 详细分析

## 1. 项目定位

原项目路径：

- [/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/README.md](/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/README.md)
- [/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/agent.py](/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/agent.py)
- [/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/dashboard.py](/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/dashboard.py)

这个项目的核心目标不是“做一个聊天机器人”，而是“做一个常驻的记忆层”。

它想解决的问题很明确：

- 普通对话式 Agent 没有持续记忆
- RAG 更偏被动检索，不主动整理内容
- conversation summary 会持续丢细节
- 需要一个像“睡眠 consolidation”一样持续整理信息的后台 Agent

一句话概括：它把“记忆”当成一个持续运行的系统，而不是一次对话里的附属功能。

## 2. 架构拆解

原项目的运行链路可以分成 5 层：

1. `SQLite` 作为持久化 memory store
2. `IngestAgent` 负责把原始输入转成结构化记忆
3. `ConsolidateAgent` 周期性把零散记忆连起来
4. `QueryAgent` 基于已有记忆回答问题
5. `aiohttp + 文件轮询 + 定时任务` 让整个系统常驻运行

它不是把所有逻辑塞给一个 prompt，而是把任务拆成三个角色：

- ingest
- consolidate
- query

再由 orchestrator 决定路由。

这是它最值得借鉴的地方：职责边界很清楚。

## 3. 数据模型设计

`agent.py` 里数据库 schema 很简单，但很有效：

### `memories`

字段大意：

- `id`
- `source`
- `raw_text`
- `summary`
- `entities`
- `topics`
- `connections`
- `importance`
- `created_at`
- `consolidated`

优点：

- 没有引入向量库，部署成本低
- 结构足以支撑后续 consolidation 和 query
- `connections` 直接存在 memory 上，方便做记忆图谱的轻量表示

问题：

- 没有版本化，memory 会被一次性写死
- `raw_text`、`summary`、`entities/topics` 都是一次抽取结果，没有置信度
- `connections` 直接写回 memory，可能重复追加，缺少去重
- 查询时只读最近 50 条 memory，规模上来后会丢上下文

## 4. 三个 Agent 的职责

### 4.1 IngestAgent

参考位置：

- [/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/agent.py#L294](/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/agent.py#L294)

职责：

- 接受文本、多模态文件
- 产出 summary、entities、topics、importance
- 调用 `store_memory`

优点：

- prompt 很直白，模型的目标非常明确
- 把“完整描述”作为 `raw_text` 存进去，避免只有摘要

问题：

- 完全依赖模型返回质量，没有本地校验层
- importance 评分没有统一标尺
- 如果同一份文件多次进入系统，没有内容去重，只是按路径去重

### 4.2 ConsolidateAgent

参考位置：

- [/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/agent.py#L313](/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/agent.py#L313)

职责：

- 读取未 consolidation 的 memories
- 找连接关系
- 生成汇总 summary 和 insight
- 标记 source memories 已 consolidation

这是原项目的灵魂。

它不是简单“总结一下最近内容”，而是在尝试把记忆变成网络：

- 哪些内容有关联
- 为什么有关联
- 有没有跨条目的高层洞察

问题：

- 一旦 memory 被标为 `consolidated=1`，后续新的强相关记忆出现时，很难再被重新纳入旧的上下文
- 只处理最近 10 条未 consolidation 记忆，规模化后容易产生局部视角
- connections 没有单独表结构，难做图分析和去重

### 4.3 QueryAgent

参考位置：

- [/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/agent.py#L327](/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/agent.py#L327)

职责：

- 读取 memories
- 读取 consolidation history
- 基于已有内容回答并引用 memory id

优点：

- “只基于记忆回答”这个约束很好，减少幻觉
- 要求带 citation，结果更像一个可追踪 memory layer

问题：

- 没有检索筛选，默认把所有 recent memory 都丢给模型
- 数据量增大后，prompt 成本和噪音都会升高

## 5. 后端基础设施

### 5.1 文件监听

参考位置：

- [/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/agent.py#L388](/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/agent.py#L388)

实现方式：

- 轮询文件夹
- 用 `processed_files` 表做已处理记录

优点：

- 不依赖 OS-specific watcher
- 简单、稳定、跨平台

缺点：

- 以文件路径去重，不是以内容哈希去重
- 文件更新后不会自动重新处理

### 5.2 定时 consolidation

参考位置：

- [/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/agent.py#L426](/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/agent.py#L426)

实现方式：

- asyncio loop 每隔固定分钟数触发一次

优点：

- 非常轻量

风险：

- 没有 job lock
- 没有失败重试策略
- 没有区分“轻 consolidation”和“深 consolidation”

### 5.3 HTTP API

参考位置：

- [/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/agent.py#L446](/Users/zonyyueli/generative-ai/gemini/agents/always-on-memory-agent/agent.py#L446)

API 很实用，覆盖了最重要的运维动作：

- ingest
- query
- status
- memories
- delete
- clear
- consolidate

这说明原作者想把它做成“后端服务”，不只是 demo 脚本。

## 6. 这个项目最聪明的地方

### 6.1 不用向量库

这是一个很强的产品判断。

它不是说向量库没用，而是说：

- 对于个人记忆层、小规模知识层、常驻助手
- “结构化摘要 + consolidation + LLM synthesis”
- 已经能覆盖很大一部分价值

这让系统极其容易跑起来。

### 6.2 主动记忆，而不是被动检索

这比普通 RAG 更接近人类记忆：

- 输入后先整理
- 间隔一段时间后再联想
- 查询时不仅靠原文，也靠 consolidation insight

这是原项目的核心理念，也是最值得保留的设计。

### 6.3 Agent 分工清楚

虽然本质上还是一个 LLM 应用，但通过角色拆分，代码和 prompt 都更容易维护。

## 7. 主要缺点和工程风险

### 7.1 数据规模上来后会退化

因为没有真正的检索层：

- query 依赖 recent memory
- consolidation 依赖 recent unconsolidated memory

记忆一多，系统会逐渐“近视”。

### 7.2 结构化结果不够稳定

`entities/topics/importance/connections` 都是模型直接生成：

- 缺少 schema 强校验
- 缺少枚举和去重
- 缺少失败回退路径

### 7.3 没有内容去重

同一篇文章换个文件名再次放进 inbox，可能会产生重复 memory。

### 7.4 缺少 retrieval 策略

原项目在“记忆存储”这一步做得不错，但在“记忆调用”这一步还比较粗糙。

更稳的做法应该是：

- 先做轻量候选召回
- 再让模型 synthesis

## 8. 适合怎样的改写

如果要把这个项目迁移到 Qwen/百炼，我认为不应该照搬 ADK 架构，而应该保留它的产品设计，再替换技术实现：

### 保留

- memory schema
- consolidation 思路
- 后台 watcher
- HTTP API
- source citation

### 替换

- Google ADK orchestrator -> 代码层 service orchestration
- Gemini multimodal -> Qwen 文本/视觉模型
- 宽松自然语言工具调用 -> 严格 JSON 输出

## 9. 我这次实现时做的取舍

基于可运行性和后续开源维护，我的新版本做了这些取舍：

- 不依赖 Google ADK
- 用 Python service layer 直接编排 ingest/query/consolidate
- 使用百炼 OpenAI 兼容接口
- 默认使用标准百炼 API Key，不默认走 coding plan key
- 首版聚焦文本、PDF、图片三类高价值输入
- 用 JSON schema 风格 prompt 提升结构稳定性

## 10. 结论

这个 Gemini 项目的价值不在于“它用了 ADK”，而在于它提出了一种很好的记忆产品形态：

- 记忆要持久化
- 记忆要主动整理
- 记忆之间要建立关系
- 查询时要给出处

如果把它继续工程化，最自然的演进路径是：

1. 保留 SQLite + structured memory 的轻量优势
2. 引入内容哈希、去重、再 consolidation 机制
3. 为 query 增加轻量检索
4. 再逐步扩展多模态与前端

这也是我在新项目里采用的方向。
