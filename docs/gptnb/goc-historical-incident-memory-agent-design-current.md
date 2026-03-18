# GOC 历史故障记忆智能体设计方案（汇报稿）

**副标题：面向阿里云稳定性治理体系的 AI-Native Diagnostic Memory Layer**

---

## 一页摘要

在 GOC 现有多智能体诊断体系中，前置智能体已经能够完成故障探索、部门诊断能力调用、计划编排与结果评估；当前仍然缺少一个专门负责**“基于历史故障进行诊断”**的专业子智能体。这个空缺，本质上不是再做一个通用问答 Agent，而是补上一层**面向故障场景的长期记忆与案例推理能力**。

本方案定义的不是“历史文档检索助手”，而是一个**历史故障记忆智能体（Historical Incident Memory Agent）**：它把历史故障、复盘、Runbook 和标准排障经验沉淀成可计算、可召回、可推理的长期诊断记忆；再把当前故障表示为一个可演进的 `incident_snapshot`，结合工作记忆、证据对齐、反证检查与候选根因排序，输出面向上层编排体系可消费的**结构化诊断信号**。

从业界趋势看，主流 Agent Memory 体系已经普遍从“把更多对话塞进上下文”转向“短期状态 + 长期记忆 + 动态提取/更新/召回”的设计：LangGraph 将 memory 区分为 thread-scoped 的短期状态与跨会话长期 memory；LlamaIndex 的 `Memory` 同时支持短期和长期记忆；Google ADK 将 `Session/State` 与 `MemoryService` 分离，Vertex AI Memory Bank 则使用 Gemini 从会话中提取关键记忆；mem0 进一步将 memory 抽象为独立的 memory layer，强调 extract / consolidate / retrieve 的长期记忆架构；Palantir Ontology 则用 object types、link types、action types 和 functions 构建可治理的语义与动作层。[1][2][3][4][5][6][7][8]

因此，这个方案不是“自创一套与业界脱节的新东西”，而是把最前沿的 **AI-native memory architecture**、**ontology-driven modeling** 和 **case-based reasoning** 方法，落到 GOC 的真实故障诊断场景里。

---

# 1. 这个是做什么

## 1.1 定位

本方案要建设的是一个嵌入 GOC 多智能体体系中的**专业诊断子智能体**：

**历史故障记忆智能体（Historical Incident Memory Agent）**。

它的角色不是替代总控编排 Agent，也不是替代各部门业务诊断 Agent，更不是直接执行生产变更。它的核心职责是：

- 把历史故障案例沉淀为可计算的长期诊断记忆；
- 把当前故障抽象成可演进的标准化故障快照；
- 基于历史案例、故障模式与证据约束，输出结构化候选根因；
- 为上层编排与评估体系提供高质量、可解释、可追溯的诊断信号。

换句话说，它解决的不是“搜到一篇像的文章”，而是：

- 当前故障更像哪类历史模式；
- 这种相似建立在什么证据上；
- 哪些前提条件已满足，哪些仍待验证；
- 哪些反证正在削弱某个根因假设；
- 下一步应该排查什么，才能把假设坐实。

这本质上是一个 **memory-native、evidence-grounded、case-based reasoning** 的诊断能力，而不是一个普通 RAG 问答器。

## 1.2 为什么需要单独建设这个智能体

复杂故障场景里，真正高价值的知识并不只存在于产品文档，更存在于历史故障、复盘结论、运行经验和排障路径里。但这些知识往往分散在工单、复盘文档、部门总结和经验沉淀中，天然存在以下问题：

- 内容非结构化，难以直接复用；
- 同一类故障在不同部门、不同产品中表述不一致；
- 历史经验无法稳定转化为当前故障的可执行诊断信号；
- 通用 RAG 可以“找相关文本”，但很难完成证据对齐、反证分析和诊断闭环。

因此，需要一个专门的智能体来承担“**历史经验 -> 诊断记忆 -> 当前故障推理**”这条链路，把 GOC 体系中的经验资产变成真正可复用的生产能力。

## 1.3 在 GOC 多智能体体系中的位置

这个智能体建议作为上层诊断编排体系中的**专业 Memory Agent** 存在：

- 上游接收：故障探索 Agent、部门诊断 Agent、告警摘要、日志摘要、指标摘要、变更摘要；
- 中间完成：标准化、召回、匹配、推理、解释；
- 下游输出：供编排 Agent 和评估 Agent 消费的结构化诊断结果。

它输出的不是长文本，而是可机读、可评估、可继续编排的 `diagnostic_signal`。

## 1.4 价值

从业务视角看，它的价值主要体现在四点：

1. **缩短 MTTR**：让系统能优先命中“历史上最像、最有用的处理路径”。
2. **放大专家经验**：把资深工程师的复盘结论转化为可持续复用的长期记忆。
3. **跨团队知识复用**：减少经验只停留在个别团队、个别人员脑中的问题。
4. **支撑 AI-native 诊断闭环**：让上层编排不是只依赖实时信号，也能调用历史经验完成多轮迭代诊断。

---

# 2. 目前其他人是怎么做的，著名 memory 方案是什么

## 2.1 行业主流趋势：从“大上下文”转向“显式记忆层”

主流 Agent 框架已经普遍把 memory 从 prompt 拼接升级为独立系统能力。LangGraph 将 memory 明确拆成两类：**短期记忆**是 thread-scoped 的 agent state，通过 checkpointer 持久化；**长期记忆**则存储跨会话、跨线程的用户级或应用级数据。LlamaIndex 的 `Memory` 类也采用同样思路，允许在一个统一接口下组合短期消息队列与长期记忆块。Google ADK 则明确区分 `Session/State` 与 `MemoryService`，把一个会话中的临时状态和跨会话可检索的长期知识分开管理。[1][2][3]

这说明业界已经形成一个共识：**真正可生产的 Agent，不靠无限堆上下文，而靠显式分层的 memory system。**

## 2.2 Google 路线：从 Session/State 到 Memory Bank，再到 Always-On Memory Agent

Google 在 ADK 中把 `Session/State` 作为单次会话的短期记忆，把 `MemoryService` 作为跨会话可搜索的长期知识；Vertex AI Memory Bank 则进一步提供托管式能力，可以基于用户与 Agent 的对话动态生成长期记忆，帮助实现跨会话连续性与上下文管理。Google Cloud 官方说明中还明确写到，Memory Bank 使用 Gemini 从会话数据中提取关键信息，只保留关键 memories 供后续使用。[3][4][5]

在此基础上，Google Cloud Platform 的开源项目 **Always On Memory Agent** 更进一步，把 memory 设计成一个“24/7 持续运行的后台进程”，持续完成摄入、整理、连接和结构化写入。它的核心表述非常典型：大多数 Agent 都会失忆，而一个真正的 memory agent 应该拥有“persistent, evolving memory”；其实现重点不是被动检索，而是“reads, thinks, and writes structured memory”。[6]

这一点对故障诊断场景非常有启发：历史故障知识不应该只是被动存在库里，而应该被持续整理、结构化沉淀、随诊断过程动态更新。

## 2.3 mem0 路线：把 Memory 提升为独立 Memory Layer

mem0 的代表性在于，它没有把 memory 当成框架内部的一个附属功能，而是将其定义为**独立的 memory layer**。其论文核心抽象非常清晰：通过持续的 **extract / consolidate / retrieve**，从长程交互中提取重要信息，构建可扩展的长期记忆，并在 LOCOMO 基准上报告了相对更高的准确率、更低的 p95 延迟和更低的 token 成本。mem0 当前文档也进一步将 memory 分成 conversation、session、user、organization 等层级，强调不同生命周期的数据应进入不同层级的记忆空间。[7][8]

这条路线和本方案高度一致：在故障场景下，历史故障案例属于长期诊断记忆，当前故障会话中的已确认事实、已排除项、当前候选根因则属于工作记忆；两者必须分层治理，而不能混成一个“大记忆表”。

## 2.4 学术与工程的共同趋势：分层内存、持续记忆、状态化智能体

更早的 MemGPT 则用“虚拟上下文管理”的方式把 memory 问题类比为操作系统中的分层内存管理：不是试图无限扩展上下文窗口，而是通过不同 memory tier 的智能切换来获得长期能力。这条思路后来在 stateful agent、memory layer、context engineering 等方向上持续演化。Letta 的官方定位则直接把自己定义为 stateful agents 平台，强调跨会话的 memory 和 context 管理。[9][10]

因此，从学术到工程，主流方向已经非常明确：

- **短期状态 / working memory**：承载当前任务的即时上下文；
- **长期记忆 / long-term memory**：承载跨会话稳定知识；
- **memory consolidation**：把高价值信息从过程状态提升为长期资产；
- **持续记忆**：不是一次性写入，而是随着交互演进不断更新。

## 2.5 Palantir 路线：从数据模型升级为 Ontology + Action Layer

如果说 mem0、Google 代表的是 memory system 的演进，那么 Palantir 代表的是另一条对企业级系统同样重要的路线：**用 Ontology 把知识、关系、动作和治理统一起来。**

Palantir Foundry 官方文档将 Ontology 描述为把企业现有数据源映射为 objects、properties 和 links 的语义基础，不只是做 schema 或 catalog，而是为 end-user workflows 提供“带治理能力的语义底座”；在此之上，Ontology 还定义 action types 和 functions，用来承载可追踪、受治理的业务动作和逻辑。Palantir 对 link types 的定义也非常适合借鉴：link 是两个 object type 之间关系的显式 schema，而不是埋在文档里的隐式文本关系。[11][12]

这给本方案一个非常重要的启发：故障诊断不能只靠“文本相似度”，还应该沉淀出自己的对象、关系与动作体系。例如：

- `故障对象`、`资源对象`、`变更对象`、`证据对象`、`根因对象`；
- `影响`、`触发`、`支持`、`反驳`、`验证`、`修复` 等关系；
- `检查日志`、`核对配置`、`查看依赖`、`回滚变更`、`验证恢复` 等动作。

这正是从“文档知识库”走向“AI-native 诊断本体”的关键一步。

## 2.6 故障诊断领域本身也在走 Ontology / Knowledge Graph 路线

故障诊断领域的研究本身也在证明这条路径是成立的。已有综述指出，fault diagnosis ontology 的核心作用，就是显式描述故障诊断中的核心概念及其关系，它本身就是 ontology-based fault diagnosis 的知识基础。近年的研究还持续将 formal ontology 与 rule-based reasoning、causal semantics 结合，用来表达结构、功能、因果与验证逻辑，并增强根因推理的可解释性。[13][14]

换句话说，把故障知识显式建模成对象、关系、前置条件、验证动作，并不是“为了包装而包装”，而是符合故障诊断本身的发展方向。

---

# 3. 我这个设计思路：和最前沿业界方案保持一致

## 3.1 核心观点

本方案不是把历史故障接进一个通用 RAG，而是构建一个**面向故障场景的 AI-native Memory Agent**。其核心设计是：

- 用 **长期诊断记忆** 管理历史故障与标准排障经验；
- 用 **工作记忆** 管理当前故障会话中的事实、假设、反证与缺口；
- 用 **故障本体** 组织对象、关系与动作；
- 用 **案例推理 + 证据约束** 输出可解释诊断信号；
- 用 **memory consolidation** 把有效诊断闭环反哺到长期知识层。

这套思路与 mem0 的 extract / consolidate / retrieve、Google 的 session / long-term memory 分层、Always On Memory Agent 的持续整理思路，以及 Palantir 的 ontology 驱动语义与动作层，是方向一致的；但它在落地上更贴近 GOC 的真实故障场景。[3][4][6][7][11]

## 3.2 我们的设计不是“聊天记忆”，而是“诊断记忆”

在通用 Agent 里，memory 常用来记住用户偏好、历史会话和任务连续性；在 GOC 场景里，我们把它升级为**诊断记忆（Diagnostic Memory）**，其核心对象不再是“用户喜欢什么”，而是：

- 某类故障的典型症状是什么；
- 哪些错误码与哪类根因高度相关；
- 某种变更事件通常会触发什么故障模式；
- 某个假设需要哪些验证动作才能成立；
- 某个历史案例在什么前提下可复用、在什么前提下不适用。

因此，本方案的 memory 天然具有更强的领域约束和更强的结构化要求。

## 3.3 核心抽象一：可演进的 `incident_snapshot`

我们不把当前故障输入定义成一张“永远固定”的字段表，而是定义为一个**可演进的通用故障快照协议**：`incident_snapshot`。

它承载的是本次故障的最小公共表达，包括：

- 产品 / 服务；
- 资源范围；
- 症状；
- 错误码；
- 影响面；
- 时间窗口；
- 最近变更；
- 当前证据；
- 已排除项；
- 扩展槽位 `extensions`。

这样做的价值在于：

- 上层输入契约可以随着专家经验演进；
- 下层推理能力不需要随每次字段变化大改；
- 当前故障可以从“自然语言描述”升级到“半结构化快照”再升级到“领域化快照”。

这和 Google / LangGraph / mem0 中“将 state 与 memory 显式建模”的思路是一致的。[1][3][8]

## 3.4 核心抽象二：长期诊断记忆 + 工作记忆

本方案明确分出两层 memory：

### （1）长期诊断记忆 Long-term Diagnostic Memory

这层保存跨会话、跨故障持续有效的知识资产，包括：

- 历史故障 `case_card`；
- 故障模式簇 `pattern_cluster`；
- 症状-根因-动作的关系边；
- 标准排障路径与 Runbook；
- 经验性验证动作模板。

### （2）工作记忆 Working Memory

这层保存本次故障会话中的短期状态，包括：

- 已确认事实；
- 已排除假设；
- 当前 top hypotheses；
- 缺失证据；
- 新增证据；
- 上层评估驳回信息。

这两个层次分别对应业界常说的 long-term memory 与 short-term / working memory，但在这里被重新定义为更适合故障诊断的 **diagnostic memory**。这也是本方案区别于通用问答 RAG 的关键点之一。[1][2][3][8]

## 3.5 核心抽象三：故障本体（Fault Ontology）

本方案建议采用“**自顶向下 + 自底向上**”的混合式建模策略来构建故障本体。

### 自顶向下（Top-down）

先由 GOC 与领域专家定义一组稳定的核心对象、关系和动作，形成中台级的诊断语义骨架。建议至少包括：

#### 对象层（Object Types）
- `Incident`
- `Service/Product`
- `Resource`
- `Symptom`
- `ErrorCode`
- `Evidence`
- `ChangeEvent`
- `RootCause`
- `DiagnosisAction`
- `MitigationAction`
- `ImpactScope`
- `TimeWindow`

#### 关系层（Link Types）
- `occurs_on`
- `impacts`
- `triggered_by`
- `supports`
- `contradicts`
- `requires_verification`
- `resolved_by`
- `belongs_to_pattern`

#### 动作层（Action Types）
- `check_logs`
- `compare_config`
- `inspect_change`
- `verify_dependency`
- `rollback_candidate_change`
- `validate_recovery`

这个设计明显借鉴了 Palantir Ontology 的 object/link/action 分层思想：对象负责定义“世界里有什么”，关系负责定义“它们如何连接”，动作负责定义“系统可以做什么”。[11][12]

### 自底向上（Bottom-up）

再从历史故障、复盘文档、工单、Runbook 和标准排障资料中，持续抽取：

- 新症状表达；
- 新错误码与别名；
- 新模式簇；
- 新关系边；
- 新验证动作；
- 新修复动作；
- 新前置条件与约束范围。

这部分由 LLM + 规则 + 人工审核共同完成，本质上是一个**ontology-guided extraction + memory consolidation** 的过程。其方法论与本体构建中“上位本体自顶向下 + 领域知识自底向上”的混合方式一致，也符合 fault diagnosis ontology 作为知识基础的研究结论。[13][14][15]

## 3.6 核心运行链路：不是问答，而是案例推理

该智能体的核心链路如下：

```mermaid
flowchart LR
    A[当前故障输入] --> B[Incident Snapshot 标准化]
    B --> C[Diagnostic Feature 抽取]
    C --> D[Working Memory / Hypothesis Board]
    C --> E[Hybrid Case Retriever]
    F[Long-term Diagnostic Memory] --> E
    E --> G[Case Matching & Reranking]
    G --> H[Evidence Alignment / Contradiction Check]
    D --> H
    H --> I[Candidate Root Causes]
    I --> J[Structured Diagnostic Signal]
    J --> K[上层编排 Agent / 评估 Agent]
    J --> L[Memory Consolidation]
    L --> F
```

这条链路的重点不在于“找到最像的文本片段”，而在于：

1. 先把当前故障转换成机器可消费的故障快照；
2. 用多路径召回拿到候选案例与模式；
3. 对候选案例做结构化匹配；
4. 做证据对齐和反证检查；
5. 输出候选根因排序、缺失证据和下一步动作；
6. 将有效诊断回写为长期记忆资产。

这与 mem0 的 extract / consolidate / retrieve、Google Always On Memory Agent 的持续整理思路高度一致，只是我们把应用场景从“个性化对话”替换成了“故障诊断”。[6][7]

## 3.7 检索主干：主干靠结构化案例推理，通用 RAG 只做补召回

本方案不反对向量检索，也不排斥现有通用 RAG 设施；但它们的定位应当非常明确：

- **规则过滤**：高精度入口，优先排除明显不相关案例；
- **全文检索**：稳定、低成本、可解释的基础召回；
- **语义召回**：补充长尾表达与非标准表述；
- **模式簇召回**：在证据不足时提供模式级参考。

因此，我们的原则不是“只用向量库”，也不是“完全不用向量库”，而是：

**主干靠结构化案例推理，语义检索只负责补召回。**

这与 Google Always On Memory Agent 强调 structured memory 而不是单纯 embedding store 的思路，以及 mem0 对不同 memory 层级的治理方式，是一致的；但我们会保留混合检索能力，以适应 GOC 真实数据的复杂性。[6][8]

## 3.8 输出：给上层系统的是 `diagnostic_signal`，不是长篇解释

本智能体的输出建议统一定义为结构化协议，例如：

- `summary`
- `top_hypotheses`
- `supporting_evidence`
- `contradicting_evidence`
- `missing_evidence`
- `recommended_checks`
- `similar_cases`
- `pattern_cluster`
- `diagnostic_gaps`

这使得它不仅可以给工程师看，也可以被编排 Agent、评估 Agent 和反馈闭环消费，形成真正的 agentic workflow。

---

# 4. POC 验证效果（截图待补）

当前 PoC 的价值，不只是证明“能搜到案例”，而是证明这条 **知识摄入 -> 知识整理 -> 故障诊断** 的闭环已经跑通。

## 4.1 页面一：知识摄入

**建议展示点：**

- 支持接入历史故障案例、复盘文档、Runbook、工单摘要等多源知识；
- 支持将原始文档自动抽取为 `case_card`；
- 支持保留来源、时间、产品、资源、错误码、症状等结构化字段；
- 支持初步去重、清洗和标准化。

**建议汇报话术：**

这一页重点证明，我们已经不是把历史资料简单塞进知识库，而是在做 **AI-native knowledge intake**：让 LLM 参与故障知识的结构化摄入，把“文档资产”转化为“诊断记忆资产”。

> 此处插入截图：知识摄入页

## 4.2 页面二：知识整理

**建议展示点：**

- 一个案例如何被沉淀为 `case_card`；
- 相似案例如何被归纳为 pattern cluster；
- 症状、错误码、根因、验证动作、修复动作之间的关系如何被整理；
- 是否支持人工确认 / 修正 / 审核。

**建议汇报话术：**

这一页重点证明，我们不是停留在“向量切块”，而是在做 **memory consolidation + ontology-guided organization**。历史故障知识正在被持续组织成一种更稳定、更可推理的故障语义网络。

> 此处插入截图：知识整理页

## 4.3 页面三：故障诊断

**建议展示点：**

- 输入一个当前故障快照；
- 输出候选根因、支持证据、反证、缺失证据、推荐检查动作、相似案例；
- 明确展示“为什么命中这个历史案例/模式”；
- 如果可能，展示不同候选根因的排序。

**建议汇报话术：**

这一页重点证明，PoC 已经具备**面向当前故障的可解释诊断能力**：系统不是只返回“相关文档”，而是输出结构化 hypothesis，并告诉我们“为什么这么判断、还缺什么证据、下一步该做什么”。这已经从传统检索式知识库，升级成了一个初步可用的 **diagnostic reasoning agent**。

> 此处插入截图：故障诊断页

## 4.4 PoC 可以重点强调的验证结论

在汇报时，建议把 PoC 结论聚焦在以下四点：

1. **知识链路跑通**：历史故障能够被结构化摄入并持续沉淀。
2. **记忆链路跑通**：长期记忆与当前工作记忆已被清晰分层。
3. **诊断链路跑通**：系统可基于历史案例输出候选根因与推荐动作。
4. **闭环链路跑通**：有效诊断结果具备反哺案例库与模式簇的能力。

如果后续补充指标，建议优先放以下几项：

- Top-1 根因命中率；
- Top-3 候选覆盖率；
- 相似案例召回准确率；
- 推荐验证动作有效率；
- 高置信错误诊断率；
- 人工采纳率 / 反馈率。

其中，最值得单独强调的是：

**高置信错误诊断率越低越好。**

因为在故障场景里，错得很自信，比不确定更危险。

---

# 5. 总结

从 GOC 当前多智能体架构出发，这个历史故障记忆智能体的建设意义非常明确：它补上的不是一个普通问答能力，而是一层面向故障场景的 **AI-native memory infrastructure**。

它向上服务于编排 Agent 和评估 Agent，向下连接历史故障、复盘资产、Runbook 和诊断经验；在中间，通过 `incident_snapshot`、长期诊断记忆、工作记忆、故障本体、案例推理和证据约束，把“历史经验”转化成“当前故障可消费的诊断信号”。

这套设计与当前业界最前沿的几条路线保持高度一致：

- 与 **mem0** 一致的，是把 memory 视为独立 memory layer，并强调 extract / consolidate / retrieve；
- 与 **Google Gemini / ADK / Memory Bank / Always On Memory Agent** 一致的，是区分 session state 与 long-term memory，并持续整理结构化记忆；
- 与 **Palantir Ontology** 一致的，是用对象、关系、动作来组织知识与诊断流程；
- 与 **故障本体与知识图谱研究** 一致的，是将结构知识、因果语义、验证动作和推理过程显式建模。

因此，这个方案的本质不是“把历史故障接进一个 RAG”，而是：

**把 GOC 的历史故障资产升级为一套可持续演进、可解释、可治理、可反哺的诊断记忆系统。**

如果用一句更适合汇报的表述来总结，这个智能体的价值可以概括为：

> **它不是把历史文档讲给系统听，而是让系统真正“记住”历史故障，并把这种记忆转化成当前诊断中的高质量判断能力。**

---

## 参考资料

[1] LangChain / LangGraph, *Memory overview*. 说明短期 memory 为 thread-scoped state，长期 memory 为跨会话 store。  
https://docs.langchain.com/oss/python/langgraph/memory

[2] LlamaIndex, *Memory | LlamaIndex OSS Documentation*. 说明 `Memory` 可同时支持短期 FIFO 消息队列与可选长期记忆。  
https://developers.llamaindex.ai/python/framework/module_guides/deploying/agents/memory/

[3] Google ADK, *Memory: Long-Term Knowledge with MemoryService*. 明确区分 `Session/State` 与跨会话长期知识。  
https://google.github.io/adk-docs/sessions/memory/

[4] Google Cloud, *Vertex AI Agent Engine Memory Bank overview*. 说明 Memory Bank 可基于用户与 Agent 的对话动态生成长期记忆。  
https://docs.cloud.google.com/agent-builder/agent-engine/memory-bank/overview

[5] Google Cloud Blog, *Remember this: Agent state and memory with ADK*. 说明 Memory Bank 使用 Gemini 从 session data 中提取 key information。  
https://cloud.google.com/blog/topics/developers-practitioners/remember-this-agent-state-and-memory-with-adk

[6] GoogleCloudPlatform, *Always On Memory Agent*. 官方开源项目，强调 persistent, evolving memory，持续处理、整理、连接结构化记忆。  
https://github.com/GoogleCloudPlatform/generative-ai/tree/main/gemini/agents/always-on-memory-agent

[7] Chhikara et al., *Mem0: Building Production-Ready AI Agents with Scalable Long-Term Memory*. arXiv:2504.19413. 提出 extract / consolidate / retrieve，并报告准确率、延迟、token 成本收益。  
https://arxiv.org/abs/2504.19413

[8] Mem0 Docs, *Memory Types*. 将 memory 分为 conversation / session / user / organization 等层级，并强调 working memory 与长期 memory 的分层。  
https://docs.mem0.ai/core-concepts/memory-types

[9] Packer et al., *MemGPT: Towards LLMs as Operating Systems*. 提出 virtual context management 和分层 memory tier。  
https://arxiv.org/abs/2310.08560

[10] Letta Docs, *Introduction to Stateful Agents*. 强调 stateful agent 需要在跨会话中维护 memory 与 context。  
https://docs.letta.com/guides/core-concepts/stateful-agents

[11] Palantir Foundry Docs, *Ontology Overview*. 说明 Ontology 使用 object types、link types、action types 与 functions 组织语义与动作层。  
https://www.palantir.com/docs/foundry/ontology/overview

[12] Palantir Foundry Docs, *Link types Overview*. 说明 link type 是两个 object types 之间关系的显式 schema。  
https://www.palantir.com/docs/foundry/object-link-types/link-types-overview

[13] Zhang et al., *Ontology-based Fault Diagnosis: A Decade in Review*. 指出 fault diagnosis ontology 用于描述故障诊断核心概念及其关系，是 ontology-based fault diagnosis 的基础。  
https://c2-group.github.io/assets/res/Ontology-based%20Fault%20Diagnosis_A%20Decade%20in%20Review.pdf

[14] MDPI, *Ontology-Based Root Cause Fault Diagnostic Reasoning for Airborne Systems*. 提出将 formal ontology model 与 rule-based reasoning 结合，并显式编码 fault-related causal semantics。  
https://www.mdpi.com/2226-4310/13/2/167

[15] Zhang Xiaomeng, *The construction of ontology: top-down approach vs bottom-up approach*. 讨论本体构建中的自顶向下与自底向上混合方法。  
https://research.polyu.edu.hk/en/publications/the-construction-of-ontology-top-down-approach-vs-bottom-up-appro/
