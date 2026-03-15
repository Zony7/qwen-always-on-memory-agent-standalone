# 2026 年 Agent Memory 方案深度研究：以 mem0、Letta、Zep、OpenViking 等为例

## 执行摘要
我把 Agent 的 Memory 视为一套“**LLM 之外的可读写外部状态系统**”：它能把对话、工具调用结果、用户偏好与任务经验沉淀下来，并在需要时检索回填，从而让智能体跨轮次/跨会话保持连贯与个性化。之所以需要它，是因为 LLM 受限于上下文窗口与成本/延迟：把全部历史塞进 prompt 会让 token 与时延随历史增长，而 OS 式分层管理（“热上下文+外部存储换入换出”）正是主流类比。citeturn12search1turn18search9  
你写的“Memoey / memo0”在公开资料中并无统一术语；我在调研中主要找到并采用“**memo0≈mem0（mem-zero）**”这一最可能定义：mem0 论文与仓库明确以“动态抽取-整合-检索显著信息”来解决多会话一致性与可部署性，并给出 LoCoMo 基准上的改进与相对 full-context 的 token/延迟收益。citeturn12search0turn7view3turn13search2  
在工程生态上，我看到的主流路线基本收敛为“**分层（短期+长期）+压缩/摘要+检索增强（向量/图谱/目录）+可更新/可删除**”。高星项目中，LangChain/LlamaIndex 提供 memory 抽象与集成；FAISS/Milvus 提供向量检索基础设施；mem0/Letta/Memobase 提供长期记忆层（画像/块/整合）；Zep/getzep/Graphiti 强调“时间知识图谱+关系感知上下文装配”；MemU/OpenViking/MemOS 则把记忆进一步向“文件系统/上下文数据库/记忆 OS”演进。我已将你提供的 OpenViking 纳入调研，它明确把 memory/resources/skills 用文件系统范式与分层加载统一管理，属于典型 memory 相关基础设施。citeturn8view0turn17view0turn7view1  

## 定义与原理
我在本文采用的定义是：**Agent Memory = 采集（capture）→抽取/压缩（extract/summarize）→存储（store）→检索（retrieve）→组装上下文（compose）→更新/遗忘（update/forget）**的系统闭环。LlamaIndex 直接把接口抽象为 `memory.put()` 与 `memory.get()`，强调这是 agentic 系统的核心组件；LangChain 也把 memory 作为智能体“记住历史、从反馈学习、适应偏好”的关键能力。citeturn18search0turn18search9  
对“episodic/semantic memory”，我采用认知科学常用划分：episodic 更像“按时间记录经历/事件流”，semantic 更像“抽象稳定事实/偏好/画像”。Tulving 的经典区分为这一工程划分提供了概念来源；同时也有 AI 长期记忆综述尝试把人类记忆结构映射到 AI 系统设计。citeturn19search0turn22search2  

下面是我用于对齐不同方案差异点的 memory pipeline（图中差异主要落在“抽取什么、如何检索、如何更新失效”三个环节）：citeturn12search3turn21search0  
```mermaid
flowchart LR
U[用户/环境输入] --> A[Agent编排器]
A --> C[采集: 对话+工具输出+观测]
C --> E[抽取/压缩/打分\n(事实/偏好/事件/摘要/重要性)]
E --> S[(存储层\nKV/SQL/向量库/图数据库/文件系统)]
A --> R[召回: 语义/关键词/规则/图查询/目录定位]
R --> P[上下文组装\n短期buffer+摘要+召回片段]
P --> L[LLM推理/行动]
L --> U2[更新/遗忘\n合并/冲突/TTL或valid_at/invalid_at]
U2 --> S
```

我也保留并复用你给的 mindmap 风格图（用于做分类树）。citeturn22search2turn12search2  
```mermaid
mindmap
  root((Agent Memory))
    Token级/短期
      上下文缓冲(Window/Token limit)
      Scratchpad/工作区
    外部长期
      Episodic 事件流(时间戳)
      Semantic 事实/画像(结构化)
      文档知识库(RAG)
    组织方式
      向量检索(ANN)
      关键词/倒排(BM25/FTS)
      图谱/多跳(GraphRAG/KG)
    动态机制
      摘要压缩
      重要性打分/遗忘(TTL)
      分层分页(OS式)
```

## 主流方案详述
下面我按“方案类型”逐项说明核心原理、典型实现（含 GitHub）、优缺点与工程代价，并在最后给出重点开源项目的星数/commit 速览（以 2026-03-14 检索为准）。

**短期记忆（Short-term / Working）**：核心是“token_limit 内保留最近消息/状态”，优点是低延迟、实现简单，缺点是窗口外失忆。LlamaIndex 文档强调短期默认是 FIFO，并提示旧的 ChatMemoryBuffer 逐步弃用；LangChain 也提供短期记忆指南。典型实现：LangChain（`langchain-ai/langchain`）、LlamaIndex（`run-llama/llama_index`）。citeturn18search4turn3view1turn3view0  

**记忆压缩/摘要（Summary/Compression）**：把早期对话编译为摘要，形成“近期原文+早期摘要”的混合上下文，控制 token 成本；风险是摘要丢细节或引入偏差，因此需保留原始日志与可回放机制。典型实现：LangChain ConversationSummaryBufferMemory（文档与实现）；不少“记忆层”项目也会在 session 结束时异步总结。citeturn18search1turn18search5turn8search0  

**检索增强记忆（RAG as Memory）**：把外部语料（文档、历史对话、知识库）当“非参数记忆”，检索 top‑k 证据再生成。RAG 论文明确讨论“参数记忆+非参数记忆（向量索引）”的组合；DPR 是常见 dense retriever 基座。典型实现：DPR（`facebookresearch/DPR`）、各类 RAG 框架（LangChain/LlamaIndex 集成）。citeturn12search2turn13search1turn13search13  

**向量数据库 + 检索器（Vector DB + Retriever）**：用 embedding 做 ANN 相似检索，优势是可扩展、语义召回强；挑战在于“检索漂移、更新一致性、成本（embedding+索引）”。LangChain 的 VectorStoreRetrieverMemory 直接把对话片段存入 VectorDB 并按“显著性”取 top‑k；FAISS 是高性能向量检索库；Milvus 是面向大规模与企业特性的向量数据库，并强调 TLS/RBAC 等安全能力（对存用户记忆很关键）。citeturn18search2turn4view0turn3view2turn2view2  

**长期记忆（Long-term）与语义记忆（Semantic Memory）**：我把这类方案理解为“可更新的稳定事实/偏好/画像”。mem0 论文提出动态抽取、整合与检索显著信息，并在 LoCoMo 上对比多类 baselines；仓库宣称相对 full-context 显著降低 token 与 p95 延迟。Memobase 则强调“用户画像+事件时间线”常驻，并在 README 中声称在线只需少量 SQL 操作、延迟可控。适用：长期个性化助手/客服；代价：冲突/过期治理与隐私边界。典型实现：mem0（`mem0ai/mem0`）、Memobase（`memodb-io/memobase`）。citeturn12search0turn7view3turn13search2turn7view0turn6view0  

**情景记忆（Episodic Memory）**：核心是“按时间记录发生过什么”（事件流），适合复盘、追踪长程因果。LoCoMo 专门评估“非常长期对话记忆”，指出长上下文或 RAG 能改善但仍显著落后人类，提示 episodic 的抽取/压缩/检索仍是难点。典型实现：LoCoMo（`snap-research/LoCoMo`，基准/数据），以及许多记忆系统里的“事件时间线”模块。citeturn13search2turn13search10turn19search0  

**图谱/关系感知记忆（Graph / Temporal Memory）**：当“关系、多跳、时效性”重要时，图结构更可解释与可控。Microsoft GraphRAG 论文与开源实现描述“实体图谱+社区摘要”两阶段索引；Zep 仓库强调用时间知识图谱做关系感知检索，并提到 `valid_at/invalid_at` 表达事实随时间演化。代价：抽取与维护更重。典型实现：GraphRAG（`microsoft/graphrag`）、Zep（`getzep/zep`）、Graphiti（`getzep/graphiti`）。citeturn13search3turn21search1turn21search5turn10view0turn17view0  

**工具化记忆（External Tools / FileSystem / Context DB）**：当记忆对象不仅是文本，还包括文件、资源、技能、工具轨迹时，系统会向“上下文工程基础设施”演进。Anthropic MCP 旨在连接助手与数据所在系统；但工具链也带来更复杂的安全面，已有 MCP 相关漏洞报道提示需做最小权限、隔离与审计。citeturn21search0turn21news47  

- **我已纳入调研的 OpenViking**：它在 README 中明确定位为“面向 AI Agents 的 Context Database”，用“文件系统范式”统一 memory/resources/skills，提供 L0/L1/L2 分层加载降低 token、目录递归检索提升效果、可视化检索轨迹提高可观测性，并包含会话结束后的记忆抽取迭代机制；我判断它属于 memory 相关项目且偏“基础设施层”。citeturn8view0turn0search15  
- 同类但不同侧重点的实现：MemU 强调“memory as file system”与 24/7 主动记忆；MemOS 自称“Memory OS”，提供统一 API、混合检索与多智能体共享等。citeturn11view0turn7view1turn6view1  

**像 Memoey/mem0 这样的具体实现**：在我采用的定义里，memo0≈mem0：核心卖点是“自动抽取/整合/检索”，并在公开材料中对比 OpenAI Memory 与 full-context 的收益；这类“通用记忆层”往往比纯框架 memory 更接近“可复用基础设施”。citeturn21search7turn12search0turn7view3  

**重点开源项目速览（2026-03-14）**（星数/commit 来自仓库页；若未来变动属正常）：  
| 项目 | GitHub | Stars / Commits | 主要功能点（我提炼） | 适用场景 | 已知限制（我提炼） |
|---|---|---:|---|---|---|
| LangChain | `https://github.com/langchain-ai/langchain` | 129k / 15,497 citeturn3view1 | 多种 memory 形态+丰富集成 | 快速原型/集成工具链 | 抽象多，版本迁移需治理 citeturn2view1 |
| LlamaIndex | `https://github.com/run-llama/llama_index` | 47.7k / 7,634 citeturn3view0 | `put/get` + 可选长期块 | 文档/数据增强 agent | 需理解 blocks 配置 citeturn18search0 |
| FAISS | `https://github.com/facebookresearch/faiss` | 39.4k / 1,794 citeturn4view0 | 高性能 ANN 库（CPU/GPU） | 自研向量检索底座 | 需自行组装成记忆系统 citeturn4view0 |
| Milvus | `https://github.com/milvus-io/milvus` | 43.3k / 24,193 citeturn3view2 | 云原生向量 DB，安全与多租户 | 大规模向量记忆/RAG | 运维复杂度更高 citeturn2view2 |
| Zep | `https://github.com/getzep/zep` | 4.2k / 330 citeturn10view0 | 上下文装配+时间图谱检索 | 生产“上下文工程” | 仓库注明 WIP/方向调整 citeturn10view0 |
| getzep（组织） | `https://github.com/getzep` | Graphiti 23.7k，Zep 仍活跃 citeturn17view0 | Graphiti：时间知识图谱底座 | 关系/时效性强场景 | 图谱抽取/维护成本高 citeturn17view0 |
| mem0 | `https://github.com/mem0ai/mem0` | 49.7k / 1,916 citeturn7view3 | 通用记忆层，多级记忆 | 个性化长期记忆 | 需处理隐私与冲突更新 citeturn12search0 |
| Letta | `https://github.com/letta-ai/letta` | 21.6k / 7,287 citeturn7view2 | stateful agent 运行时+记忆块 | 长期运行有状态 agent | 系统较重，集成面广 citeturn6view2 |
| Memobase | `https://github.com/memodb-io/memobase` | 2.6k / 467 citeturn7view0 | 用户画像+事件时间线 | 画像驱动个性化 | 非专用知识库检索方案 citeturn6view0 |
| MemU | `https://github.com/NevaMind-AI/MemU` | 12.9k / 283 citeturn11view0 | 主动记忆+文件系统范式 | 24/7 主动助手 | 权限与误触发治理敏感 citeturn11view0 |
| MemOS | `https://github.com/MemTensor/MemOS` | 6.8k / 1,085 citeturn7view1 | “Memory OS”统一 API+混合检索 | 平台化记忆管理 | 系统复杂，需评估收益 citeturn6view1 |
| OpenViking | `https://github.com/volcengine/OpenViking` | 9.2k / 362 citeturn8view0 | Context DB：目录/分层/可观测 | 上下文治理基础设施 | 需与现有工具链对齐 citeturn8view0 |

此外我也纳入了行业权威站点的“记忆”视角：OpenAI 明确说明 ChatGPT 记忆可自动保存/合并/删除且用户可控；Papers with Code（作为论文-代码索引站点）也仍可作为检索入口，但我在本报告主要以 GitHub 与 arXiv 为准据。citeturn12search3turn12search7turn22search0  

## 对比表格
你未指定预算、目标平台（云/本地）、数据规模与隐私法规；这会显著影响：是否自建 Milvus/FAISS、是否用托管记忆服务、是否允许云存储用户记忆、是否必须做 RBAC/TLS/审计与可删除等。citeturn2view2turn12search3  

| 方案类型 | 持久性 | 检索延迟 | 成本估计 | 一致性/时效性 | 可解释性 | 实现复杂度 | 隐私/安全风险 | 适合任务示例 |
|---|---|---|---|---|---|---|---|---|
| 短期 Buffer | 会话内 | 低 | 低（主要 token） | 低 | 高 | 低 | 低 | 短对话助手 citeturn18search4 |
| 摘要/压缩 | 会话内延展 | 中 | 中（摘要调用+token） | 中 | 中 | 中 | 中 | 长会话保主线 citeturn18search1 |
| RAG | 跨会话/跨任务 | 中 | 中（embedding+检索） | 中（依赖更新） | 中（可给证据） | 中 | 中 | 企业知识问答 citeturn12search2 |
| 向量库+检索器 | 跨会话 | 中 | 中-高（存储/索引） | 中 | 中 | 中 | 中 | 大规模语义召回 citeturn4view0turn3view2 |
| 语义画像（Semantic） | 跨会话长期 | 低-中 | 中 | 高（可更新/合并） | 高 | 中 | 高 | 个性化偏好/画像 citeturn6view0turn12search3 |
| 事件流（Episodic） | 跨会话长期 | 中 | 中 | 中-高（需时间治理） | 中 | 中 | 中 | 复盘/时序追问 citeturn13search2 |
| 图谱/时间有效性 | 跨会话长期 | 中-高 | 高 | 高（valid/invalid） | 高 | 高 | 中-高 | 多跳关系/变化事实 citeturn10view0turn13search3 |
| 工具化/上下文 DB | 依赖外部系统 | 中-高 | 不定 | 高（取最新） | 高 | 高 | 高 | 内部系统联动/可观测检索链 citeturn21search0turn8view0turn21news47 |

## 实践建议
在“预算/平台/规模/法规均未指定”的前提下，我给出一个可落地的选型顺序：我会先用 **短期 Buffer + 摘要** 把 token 成本控制住，再按需求叠加 **RAG/向量检索**；当我需要“长期一致的个性化”时再上 **语义画像/通用记忆层（mem0/Memobase）**；当“关系与时效性”导致失败时再引入 **图谱/时间有效性（GraphRAG/Zep/Graphiti）**；若要把 memory/resources/skills 统一治理、并要求可观测检索链，我会更偏向 **OpenViking/MemU/MemOS** 这类基础设施，但会同步把权限、审计、可删除设计当成一等公民。citeturn18search2turn7view3turn10view0turn8view0turn21news47  
同时我建议在实践建议里显式区分“领域知识/组织知识”与“通用/个人记忆”：领域知识更应作为“可引用的知识库（source of truth）”通过检索获得，而个人记忆更适合作为偏好/画像/进行中状态沉淀；这一点能减少“记忆过时导致胡说”的风险。citeturn12search2turn12search3  

我再用一张时间线把主流思路演进串起来（便于你写报告的“为什么现在流行这些方案”）：citeturn19search0turn12search2turn12search1turn13search2turn21search0turn8view0  
```mermaid
timeline
  title Agent Memory 主流思路演进（我用于组织实践建议）
  1972 : Tulving 提出 episodic vs semantic
  2020 : DPR/RAG 把“外部向量索引=非参数记忆”系统化
  2023 : MemGPT 引入 OS 式“虚拟上下文管理/分层换入换出”
  2024 : LoCoMo 让“非常长期对话记忆”可评测
  2024 : MCP 推动“工具化上下文连接”标准化
  2025-2026 : mem0、Zep、MemU/MemOS、OpenViking 等把记忆基础设施化
```

## 结论
我认为 2026 年的 agent memory 选型，本质是在**容量（长期）/成本（token）/相关性（检索）/一致性（更新与时效）/安全（隐私与权限）**之间做系统权衡。最稳妥的工程路径是“分层+检索增强”：短期 buffer 保流畅、摘要控成本、向量/图谱/目录解决可扩展召回、语义画像保证长期一致，并提供显式更新/删除与审计。OpenViking 代表了把记忆上升到“上下文数据库”的方向；mem0/Letta/Memobase/Zep/MemU/MemOS 则分别代表“通用记忆层、stateful 运行时、画像/时间线、时间图谱上下文装配、文件系统主动记忆、记忆 OS”的不同落地形态。citeturn8view0turn7view3turn7view2turn6view0turn10view0turn11view0turn7view1  

## 参考来源链接
```text
# GitHub（用户要求的重点仓库）
https://github.com/langchain-ai/langchain
https://github.com/run-llama/llama_index
https://github.com/facebookresearch/faiss
https://github.com/milvus-io/milvus
https://github.com/getzep
https://github.com/getzep/zep
https://github.com/getzep/graphiti
https://github.com/mem0ai/mem0
https://github.com/letta-ai/letta
https://github.com/memodb-io/memobase
https://github.com/NevaMind-AI/MemU
https://github.com/MemTensor/MemOS
https://github.com/volcengine/OpenViking
https://github.com/microsoft/graphrag
https://github.com/facebookresearch/DPR
https://github.com/snap-research/LoCoMo

# 论文 / 基准（ArXiv 等）
https://arxiv.org/abs/2504.19413            # mem0
https://mem0.ai/research                    # mem0 research page
https://arxiv.org/abs/2310.08560            # MemGPT
https://arxiv.org/abs/2005.11401            # RAG
https://arxiv.org/abs/2004.04906            # DPR
https://arxiv.org/abs/2402.17753            # LoCoMo
https://snap-research.github.io/locomo/
https://arxiv.org/abs/2404.16130            # GraphRAG
https://arxiv.org/abs/2411.00489            # AI long-term memory survey
https://garfield.library.upenn.edu/classics1987/A1987K827500001.pdf  # Tulving episodic/semantic

# 官方与行业权威
https://developers.llamaindex.ai/python/framework/module_guides/deploying/agents/memory/
https://python.langchain.com.cn/docs/modules/memory/how_to/vectorstore_retriever_memory
https://python.langchain.com.cn/docs/modules/memory/how_to/summary_buffer
https://reference.langchain.com/v0.3/python/community/memory/langchain_community.memory.kg.ConversationKGMemory.html
https://www.anthropic.com/news/model-context-protocol
https://help.openai.com/en/articles/8590148-memory-faq
https://openai.com/zh-Hans-CN/index/memory-and-new-controls-for-chatgpt/
https://microsoft.github.io/graphrag/
https://paperswithcode.co/
```