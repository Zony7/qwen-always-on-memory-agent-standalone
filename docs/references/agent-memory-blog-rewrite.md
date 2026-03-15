# 2026 年再看 Agent Memory：从 mem0、Letta、Zep 到 OpenViking，记忆正在从功能变成基础设施

过去两年，Agent 领域最容易被误解的一个词就是 **memory**。很多讨论把它等同于“把更多历史塞进 context window”，但今天更准确的说法已经变成：**Agent Memory 是一套围绕采集、抽取、存储、召回、更新与遗忘展开的外部状态系统**。LlamaIndex 已把 memory 明确写成 agentic system 的核心组件；LangChain 把短期记忆与长期记忆拆成两套机制；Anthropic 的 MCP 则把模型连接外部系统的方式推进成开放协议。记忆不再只是 prompt engineering 的补丁，而是上下文工程的底座。 ([LlamaIndex OSS Documentation][1])

“大上下文”当然有用，但它并没有消灭 memory 问题。LangChain 官方文档明确指出，长对话会让模型更慢、更贵，也更容易被陈旧或无关信息分散注意力；MemGPT 则把这个问题类比为操作系统里的“虚拟内存”，强调上下文窗口只是快层，外部存储与换入换出策略才是长程任务真正的关键；mem0 的论文和官方研究页也沿着这条路继续推进，把长期一致性、召回相关性与部署成本放到同一个工程框架里讨论。 ([LangChain 文档][2])

从产品层面看，OpenAI 对 ChatGPT Memory 的定义也很有代表性：记忆更适合保存高层次偏好和长期有用的信息，而不适合拿来存大段逐字文本或模板。这恰好点出了 Agent Memory 的边界，**它更像经过筛选的可读写状态，而不是一份无限膨胀的聊天日志**。 ([OpenAI Help Center][3])

可以把它画成下面这条闭环：写入不是简单 append，读取也不是简单 top-k；真正决定系统质量的，是中间的抽取、压缩、过滤、冲突处理与遗忘机制。这个闭环可以从 mem0 的“extract / consolidate / retrieve”，LlamaIndex 的 `put/get`，以及 Graphiti 对时序事实的持续更新里看得很清楚。 ([Mem0][4])

```mermaid
flowchart LR
    A[输入: 对话 工具输出 环境事件] --> B[提取: 偏好 事实 任务线索]
    B --> C[判定: 保留 合并 丢弃]
    C --> D[(存储层)]
    D --> E[召回: 语义检索 规则 图查询 目录定位]
    E --> F[上下文装配]
    F --> G[LLM 推理与行动]
    G --> H[更新 冲突处理 遗忘]
    H --> D
```

## Memory 到底分几层

第一层是**短期记忆**，解决的是同一条线程里的连续性。LangChain 当前官方方案用 checkpointer 管理线程级状态；LlamaIndex 的新 `Memory` 类也把短期记忆建模成可写可读的消息状态，并明确标注旧的 `ChatMemoryBuffer` 已经弃用。第二层是**长期语义记忆**，处理跨会话仍然成立的偏好、画像、规则和长期目标。再往上是**情景记忆**，它记的不是“用户是谁”，而是“之前发生过什么”。 ([LangChain 文档][2])

这种“语义记忆 / 情景记忆”的区分并不是工程界凭空发明的。Tulving 在认知科学中提出的 episodic / semantic distinction，至今仍是很多 AI memory 论文的概念来源；而 LoCoMo 进一步把“超长、多会话对话记忆”做成了 benchmark，结果显示，即便有长上下文和 RAG，模型在长程时间关系与因果理解上仍明显落后于人类。 ([科学直通车][5])

还有一层经常被混淆的东西叫**外部知识**。RAG 论文把外部索引明确定义成一种 non-parametric memory，这没问题；但它更像“知识记忆”，不等于“个人记忆”。价格、政策、代码仓库、产品文档这类内容更新快、需要可追溯，更稳妥的做法通常是放到知识库里检索；个人偏好、关系、任务状态，才更适合沉淀到 memory layer。OpenAI 的 Memory FAQ 对“高层次偏好优先、逐字文本不适合”的表述，和这条分界线其实是吻合的。 ([arXiv][6])

```mermaid
graph TD
    A[Agent Memory] --> B[短期记忆<br/>线程内状态 最近消息]
    A --> C[长期语义记忆<br/>偏好 画像 稳定规则]
    A --> D[情景记忆<br/>事件 经历 任务轨迹]
    A --> E[外部知识<br/>文档 数据库 API]
```

## 2026 年的主流路线，不只是“向量库 + RAG”

如果已经在用 LangChain 或 LlamaIndex，最自然的起点通常不是再接一个“记忆平台”，而是先把框架自己的 memory 用对。LangChain 现在的主线已经很清楚：短期记忆靠线程状态与 checkpointer，长期记忆靠 LangGraph persistence / store；LlamaIndex 则把 `memory.put()` / `memory.get()` 作为统一接口。这条路线的优势是离 runtime 最近、接入成本低，适合快速做出稳定的会话连续性。 ([LangChain 文档][2])

mem0 代表的是另一条路线：把记忆从框架细节提升为**独立可复用的 memory layer**。它的官方定位就是 universal memory layer，核心是从对话里动态抽取、整合、检索重要信息，而不是把完整历史原封不动塞回去。mem0 的论文在作者实验设置中报告了相对 full-context 的准确率、token 成本和 p95 延迟优势。与之相近但更聚焦的，是 Memobase 这种 **profile-first** 的方案：它把自己定义成 user profile-based long-term memory，更适合“系统中心问题是记住用户”而不是“统一管理所有上下文”的场景。 ([GitHub][7])

Letta 更适合被理解为 **stateful agent runtime**，而不只是“又一个带记忆的库”。它当前官方文档持续强调 stateful agents、core memory 和跨会话持续更新；官方 GitHub 也明确保留了它和 MemGPT 的研究脉络。换句话说，Letta 解决的不只是“把记忆存哪”，而是“Agent 怎样带着记忆长期活着并持续学习”。这也是它和通用 memory layer 最大的不同。 ([Letta Docs][8])

当任务开始依赖关系、多跳推理和事实随时间变化时，图结构的价值会迅速上升。Zep 当前把自己定位为 context engineering platform，而它背后的 Graphiti 则是 temporally-aware knowledge graph 框架，支持随着新信息到来实时增量更新图谱，并用 `valid_at` / `invalid_at` 这类时间属性表示事实何时成立、何时失效。同一方向上，Microsoft Research 的 GraphRAG 也把“知识图谱 + community summaries”做成了查询时的上下文增强范式。对于“这个关系现在还成立吗”“这个偏好是什么时候变的”这类问题，图方案通常比单纯向量检索更自然。 ([Zep Help][9])

OpenViking、memU、MemOS 则代表了更进一步的趋势：**记忆正在从功能变成基础设施**。OpenViking 的官方定位是面向 AI Agents 的 context database，用“文件系统范式”统一管理 memory、resources 和 skills，并通过 L0 / L1 / L2 分层加载、目录递归检索和检索链路可视化来降低 token 成本、提高可观察性。memU 把重点放在 24/7 proactive agents 的持续记忆与主动理解；MemOS 更直接把自己定义成 Memory Operating System，强调把 memory 当作一等系统资源统一 store / retrieve / manage。 ([GitHub][10])

FAISS 和 Milvus 当然重要，但更准确的说法是：它们是 memory / RAG / context system 常见的**底层检索基建**，而不是完整的 memory 答案。FAISS 是高性能相似度检索库；Milvus 是面向大规模生产环境的向量数据库，并提供多租户、TLS 与 RBAC 等企业能力。很多记忆系统最终都会落在这类基础设施之上，但“该记什么、何时更新、如何失效、怎么回看召回链路”这些问题，仍然需要记忆层自己回答。 ([GitHub][11])

```mermaid
sequenceDiagram
    participant U as 用户
    participant A as Agent
    participant M as Memory Layer
    participant R as Retriever/Graph
    participant L as LLM

    U->>A: 新输入 / 新任务
    A->>M: 提取值得保留的信息
    M-->>A: 写入 合并 去重 失效处理
    A->>R: 基于当前目标召回相关上下文
    R-->>A: 片段 事实 关系 时间线
    A->>L: 当前消息 + 召回结果 + 系统规则
    L-->>A: 回答 / 工具调用 / 决策
    A->>M: 更新状态或遗忘过期事实
```

## 选型不要从项目名开始，而要从失败模式开始

更有效的问法不是“现在最火的 memory 项目是什么”，而是“系统最常见的失败到底是什么”。如果失败主要发生在单条会话里，先用短期记忆加消息裁剪或摘要就够；如果失败主要是跨会话个性化不足，mem0、Memobase、LangChain Store 或 Letta 会更合适；如果失败集中在关系、时间变化和多跳事实，Zep/Graphiti 或 GraphRAG 更对路；如果问题已经扩展到 memory、resources、skills 的统一管理，OpenViking、MemOS、memU 这类 context infrastructure 才真正进入候选名单。 ([LangChain 文档][2])

只解决会话内连续性，先上短期记忆和摘要。 ([LangChain 文档][2])  
需要跨会话个性化，优先 mem0、Memobase 或 Letta。 ([Mem0][4])  
时间、关系、多跳推理很关键，优先 Zep/Graphiti 或 GraphRAG。 ([Zep Help][12])  
要统一 memory、resources、skills，再看 OpenViking、MemOS、memU。 ([GitHub][10])  
如果核心只是文档问答，RAG + FAISS/Milvus 往往就够，不必把“个人记忆”硬塞成事实真相库。 ([arXiv][6])

```mermaid
flowchart TD
    A[你的 Agent 最需要什么] --> B{只是会话内连续性?}
    B -- 是 --> C[短期记忆 + 摘要/裁剪]
    B -- 否 --> D{需要跨会话个性化?}
    D -- 是 --> E[mem0 / Memobase / Letta / Store]
    D -- 否 --> F{重点是知识问答?}
    F -- 是 --> G[RAG + FAISS/Milvus]
    F -- 否 --> H{关系 时间变化 多跳推理重要吗?}
    H -- 是 --> I[Zep / Graphiti / GraphRAG]
    H -- 否 --> J{要统一 memory resources skills?}
    J -- 是 --> K[OpenViking / MemOS / memU]
    J -- 否 --> L[回到运行时层重新拆解需求]
```

## 真正难的不是“记住”，而是“该忘什么”

工程里最棘手的问题，往往不是写入成功，而是生命周期管理。OpenAI 的 Memory FAQ 之所以值得反复看，不是因为它讲了某个算法，而是因为它把现实世界里 memory 必须面对的问题讲得非常清楚：用户需要能查看、删除、关闭记忆；系统不应该默认把所有历史都变成长期资产；记忆也不适合保存大量逐字文本。Zep/Graphiti 用时间属性显式表示事实的生效与失效，正是另一种“可治理记忆”的体现。 ([OpenAI Help Center][3])

一旦记忆开始连接业务数据和工具系统，治理层就必须和检索层同时设计。Milvus 官方文档已经把 TLS 与 RBAC 写成标准能力；Anthropic 对 MCP 的定义也意味着模型正在直接连接内容仓库、业务工具和开发环境。到了这一步，删除、权限、隔离、审计和可观测性都不再是“后补的安全功能”，而是 memory system 的一部分。 ([Milvus][13])

```mermaid
timeline
    title Agent Memory 的主流演进
    2020 : RAG 将显式外部非参数记忆带入生成系统
    2023 : MemGPT 用 OS 式虚拟上下文管理重写 memory 问题
    2024 : LoCoMo 让超长对话记忆开始可评测
    2025 : mem0 把长期记忆层推向更标准化的工程实现
    2025-2026 : Zep Graphiti OpenViking MemOS memU 将 memory 扩展为 context infrastructure
```

## 结语

2026 年的 Agent Memory，已经很难再用“聊天记录存哪里”来概括。更贴切的理解是：它是一套决定**什么值得留下、什么该被召回、什么已经失效、什么必须可删**的系统能力。mem0 代表可复用的长期记忆层，Letta 代表 stateful runtime，Zep/Graphiti 代表时间图谱，OpenViking 代表 context database，MemOS 与 memU 代表 memory-as-infrastructure，而 FAISS / Milvus 则提供了这些系统赖以运行的检索底座。真正成熟的 Agent，不是“永远不忘”，而是**在正确的层里，记住真正重要的事**。 ([Mem0][4])

[1]: https://developers.llamaindex.ai/python/framework/module_guides/deploying/agents/memory/?utm_source=chatgpt.com "Memory | LlamaIndex OSS Documentation"
[2]: https://docs.langchain.com/oss/python/langchain/short-term-memory "Short-term memory - Docs by LangChain"
[3]: https://help.openai.com/en/articles/8590148-memory-in-chatgpt?utm_source=chatgpt.com "Memory FAQ - OpenAI Help Center"
[4]: https://mem0.ai/research?utm_source=chatgpt.com "AI Memory Research: 26% Accuracy Boost for LLMs | Mem0"
[5]: https://www.sciencedirect.com/science/article/pii/S0028393220300373?utm_source=chatgpt.com "An historical perspective on Endel Tulving's episodic-semantic ..."
[6]: https://arxiv.org/abs/2005.11401?utm_source=chatgpt.com "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks"
[7]: https://github.com/mem0ai/mem0?utm_source=chatgpt.com "GitHub - mem0ai/mem0: Universal memory layer for AI Agents"
[8]: https://docs.letta.com/guides/core-concepts/stateful-agents?utm_source=chatgpt.com "Introduction to Stateful Agents | Letta Docs"
[9]: https://help.getzep.com/overview?utm_source=chatgpt.com "Welcome to Zep! | Zep Documentation"
[10]: https://github.com/volcengine/OpenViking/blob/main/README_CN.md?utm_source=chatgpt.com "OpenViking/README_CN.md at main · volcengine/OpenViking"
[11]: https://github.com/facebookresearch/faiss?utm_source=chatgpt.com "GitHub - facebookresearch/faiss: A library for efficient similarity ..."
[12]: https://help.getzep.com/graphiti/getting-started/welcome?utm_source=chatgpt.com "Welcome to Graphiti! | Zep Documentation"
[13]: https://milvus.io/docs/tls.md?utm_source=chatgpt.com "Encryption in Transit | Milvus Documentation"
