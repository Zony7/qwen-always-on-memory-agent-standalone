# 从知识沉淀到长期记忆基础设施：面向冰山引擎 AIOps 多智能体架构的 AI-Native Historical Incident Memory Agent

**副标题：从文档资产、检索能力到 Long-term Diagnostic Memory Infrastructure**

---

## 一页摘要

在冰山引擎已经落地、面向超大规模云环境的 AIOps 多智能体诊断架构中，故障探索、跨域诊断、计划编排、评估与结果汇总已经可以由多个智能体协同完成。  
在这样的体系里，**短期记忆**已经有了比较扎实的工程承载，因为线程内状态、临时事实和中间变量已经可以通过 LangGraph state 等机制显式管理。[1]

在这个基础之上，下一步更值得增强的是另一层能力：

> **历史经验能不能以长期记忆的形式进入当前诊断闭环。**

从这个角度看，当前要建设的并不是一个普通的问答 Agent，而是一层面向冰山引擎 AIOps 多智能体架构的 **长期记忆基础设施**。

这层基础设施有两个鲜明特征：

- **短期记忆已经有归宿**：当前线程内的状态、事实与中间变量，已经可以放在 LangGraph state 中管理；
- **长期记忆仍有进一步系统化的提升空间**：历史故障、复盘、Runbook、经验模式、验证动作、修复路径，可以进一步被统一提升为可计算、可更新、可治理的长期记忆层。

沿着这条思路，过去的知识库和检索体系可以被理解为长期记忆的第一阶段能力：它们解决了“经验是否沉淀下来”“经验是否可以被找到”的问题；而当前更有价值的演进方向，是让长期记忆从“文档资产”继续走向“结构化、模式化、状态化与推理化”。

因此，这个项目最合适的定位不是“再做一个检索器”，而是：

> **在现有知识沉淀与检索能力之上，建设一层面向故障场景的 Long-term Diagnostic Memory Infrastructure；而 Historical Incident Memory Agent，是这层基础设施在诊断运行时里的具体体现。**

从业界最新方向看，这个判断并不孤立：

- LangGraph、LlamaIndex、Google ADK 正在把 memory 从 prompt 补丁升级为显式系统能力。[1][2][3]
- mem0 把 memory 明确提升为 `extract / consolidate / retrieve` 的独立 memory layer。[5][6]
- Letta、Graphiti、OpenViking、Always-On Memory Agent 等系统正在把 memory 推向 stateful runtime / context infrastructure。[7][8][9][13]
- Palantir Ontology 则给出了企业级的 object / link / action 语义组织方式。[10][11]

所以，这个方案的本质不是“把历史案例接进一个检索接口”，而是：

> **把历史故障资产升级成一套 AI-Native 的长期记忆基础设施，并通过 Memory Agent 在当前诊断里把它真正用起来。**

如果只和公开资料中能看到的主流路线相比，这种“短期状态 + 长期记忆 + 本体语义 + 诊断编排”的分层方式，已经与当前国际上最前沿的 agent memory / stateful runtime / ontology-driven architecture 高度同构；差异主要不在理念是否成立，而在于是否把它真正做进 AIOps 的生产诊断场景里。[1][3][5][7][8][10]

---

## 1. 先把定义说清楚：什么叫“长期记忆基础设施”

### 1.1 一个更准确的定位

这套方案最稳妥的定义方式是：

> **长期记忆基础设施（Long-term Memory Infrastructure）**  
> 面向稳定性场景，用于持续摄取、抽取、存储、归纳、召回和更新历史故障经验的一层基础能力。

而“Historical Incident Memory Agent”则可以理解为：

> **这层长期记忆基础设施在诊断运行时中的智能体化入口。**

也就是说：

- `Infrastructure` 负责长期沉淀、组织、治理和供给
- `Memory Agent` 负责在当前诊断现场调用它、消费它、更新它

这个说法会比单纯说“做一个记忆 Agent”更完整，也更适合对上汇报。

### 1.2 既有知识库与检索能力算不算长期记忆

我的判断是：**算，但更接近长期记忆的早期形态，或者说文档型长期记忆。**

更准确地说：

- 知识库：解决“历史信息是否存在”
- 搜索 / 检索增强：解决“历史信息是否可被召回”
- 长期记忆基础设施：解决“历史信息是否能被持续结构化、模式化、状态化并参与推理”

所以，既有知识库和检索增强并没有错，反而是这件事的基础。  
只是当系统要进入多智能体编排和复杂诊断时，**长期记忆不能只停留在文档和 chunk 层**，还需要继续升级为：

- case memory
- pattern memory
- working memory
- ontology
- diagnostic signal

这一步，才是这次方案最值得继续增强的能力。

### 1.3 短期记忆和长期记忆的边界

你已经明确了一个很关键的前提：  
**短期记忆目前已经通过 LangGraph state 实现。**[1]

这意味着当前方案应当聚焦的，不是 thread 内临时状态，而是跨故障、跨会话、跨团队的长期经验层。

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#F7FAFF", "primaryTextColor": "#111827", "primaryBorderColor": "#4F46E5", "lineColor": "#64748B", "secondaryColor": "#EEF2FF", "tertiaryColor": "#F8FAFC", "fontFamily": "PingFang SC, Microsoft YaHei, Arial"}}}%%
flowchart TB
    classDef short fill:#EEF6FF,stroke:#2563EB,stroke-width:2px,color:#0F172A;
    classDef long fill:#F3E8FF,stroke:#7C3AED,stroke-width:2px,color:#0F172A;
    classDef runtime fill:#ECFDF5,stroke:#059669,stroke-width:2px,color:#0F172A;
    classDef output fill:#FFF7ED,stroke:#EA580C,stroke-width:2px,color:#0F172A;

    A["当前故障输入<br/>告警 / 日志 / 变更 / 人工描述"]:::runtime --> B["LangGraph State<br/>短期记忆 / 线程状态"]:::short
    B --> C["Historical Incident Memory Agent<br/>诊断运行时入口"]:::runtime
    D["Long-term Memory Infrastructure<br/>Cases / Patterns / Runbooks / Ontology"]:::long --> C
    C --> E["Diagnostic Signal<br/>候选根因 / 证据 / 缺口 / 动作"]:::output
```

这个图对应的核心结论是：

> **短期记忆由运行时状态承载，长期记忆由基础设施承载，Memory Agent 负责把两者接起来。**

---

## 2. 为什么今天更前沿的方向是“Memory as Infrastructure”

过去两年，Agent 领域对 memory 的理解已经明显从“功能模块”走向“基础设施层”。

这件事可以概括为四个变化：

### 2.1 从“大上下文”走向“显式记忆层”

LangGraph、LlamaIndex、Google ADK 等路线都在强调：[1][2][3]

- 短期状态需要显式建模
- 长期记忆需要显式存储
- 记忆不应该只是历史消息拼接

这说明 memory 已经不是 prompt engineering 的附属物，而是 agentic runtime 的一部分。

### 2.2 从“存下来”走向“extract / consolidate / retrieve”

mem0 最有代表性的贡献，不是把 memory 存进某个库，而是把它抽象成一条完整闭环：[5][6]

- `extract`
- `consolidate`
- `retrieve`

这套闭环非常适合故障诊断，因为历史故障天然就需要：

- 抽取结构化案例
- 归纳模式与关系
- 在当前故障中召回相关经验

### 2.3 从“会话能力”走向“状态化运行时”

Letta、Graphiti 这一类系统的价值在于，它们不只是强调“长期记忆”，而是强调：[7][9]

- stateful agents
- temporal knowledge
- context engineering

也就是说，Agent 必须带着记忆活着，而不是每次都重新开始。更早的 MemGPT 也把这个问题明确类比为分层内存管理，而不是单纯增加上下文窗口。[12]

### 2.4 从“数据模型”走向“Ontology + Action Layer”

Palantir Ontology 和 OpenViking 这类系统带来的启发，是把 memory 继续往更高层次组织：[8][10][11]

- 对象
- 关系
- 动作
- 技能
- 资源

当系统走到这一步，memory 已经不只是“数据存哪”，而是“系统如何组织现实世界”。

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#FFFFFF", "primaryTextColor": "#111827", "primaryBorderColor": "#2563EB", "lineColor": "#94A3B8", "secondaryColor": "#F8FAFC", "tertiaryColor": "#F1F5F9", "fontFamily": "PingFang SC, Microsoft YaHei, Arial"}}}%%
flowchart LR
    classDef stage1 fill:#EEF6FF,stroke:#2563EB,stroke-width:2px,color:#0F172A;
    classDef stage2 fill:#F3E8FF,stroke:#7C3AED,stroke-width:2px,color:#0F172A;
    classDef stage3 fill:#ECFDF5,stroke:#059669,stroke-width:2px,color:#0F172A;
    classDef stage4 fill:#FFF7ED,stroke:#EA580C,stroke-width:2px,color:#0F172A;

    A["知识沉淀<br/>Knowledge Base"]:::stage1 --> B["知识召回<br/>Search / Retrieval"]:::stage1
    B --> C["Memory Layer<br/>Extract / Consolidate / Retrieve"]:::stage2
    C --> D["Stateful Runtime<br/>Working Memory / Agent State"]:::stage3
    D --> E["Ontology & Action Layer<br/>Object / Link / Action / Skill"]:::stage4
```

这也是为什么，把当前方案定义成“长期记忆基础设施”，会比定义成“一个诊断插件”更贴近前沿方向。

---

## 3. 这套方案在冰山引擎 AIOps 多智能体架构里的真正位置

最准确的说法不是“新做一个 Agent”，而是：

> **在现有多智能体诊断体系中，进一步增强“历史经验推理层”。**

这个层次负责的不是总控编排，也不是部门诊断，而是把历史经验从“资产”变成“能力”。

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#F5F9FF", "primaryTextColor": "#1F2937", "primaryBorderColor": "#5B8FF9", "lineColor": "#7C8DA6", "secondaryColor": "#EEF5FF", "tertiaryColor": "#F8FBFF", "fontFamily": "PingFang SC, Microsoft YaHei, Arial"}}}%%
flowchart LR
    classDef highlight fill:#E8F1FF,stroke:#2563EB,stroke-width:2px,color:#0F172A;
    classDef core fill:#F8FBFF,stroke:#5B8FF9,stroke-width:1.5px,color:#0F172A;
    classDef upstream fill:#F6FFED,stroke:#52C41A,stroke-width:1.5px,color:#0F172A;
    classDef downstream fill:#FFF7E6,stroke:#FA8C16,stroke-width:1.5px,color:#0F172A;
    classDef platform fill:#F9F0FF,stroke:#722ED1,stroke-width:1.5px,color:#0F172A;

    U1[故障探索 Agent]:::upstream --> M
    U2[各部门诊断 Agent]:::upstream --> M
    U3[告警 / 日志 / 指标 / 变更摘要]:::upstream --> M

    subgraph AIOPS[冰山引擎 AIOps 多智能体诊断体系]
        direction LR
        P[计划 / 编排 Agent]:::core --> M[Historical Incident Memory Agent<br/>长期记忆运行时入口]:::highlight
        M --> E[评估 Agent]:::core
        E --> O[统一诊断输出]:::downstream
    end

    M --> K1[长期诊断记忆<br/>Cases / Patterns / Runbooks]:::platform
    M --> K2[LangGraph 短期状态<br/>Facts / Hypotheses / Gaps]:::platform
    M --> K3[故障本体<br/>Object / Link / Action]:::platform
```

这页图想表达的不是结构炫酷，而是一个非常关键的判断：

> **Memory Agent 的价值，在于它让历史经验第一次以系统化方式进入多智能体诊断流程。**

---

## 4. 核心设计：把“历史故障”从文档资产升级为诊断记忆

如果用一句话概括这套设计，可以说：

> **我们不是把历史故障接进一个问答器，而是在建设一套面向故障场景的 Diagnostic Memory Model。**

这个模型最核心的三个抽象是：

### 4.1 `incident_snapshot`

它不是一张写死的字段表，而是一个可演进的故障状态协议。  
它的作用是把当前故障从原始自然语言输入，提升为机器可消费的状态表达。

### 4.2 `long-term diagnostic memory`

它保存跨会话、跨故障持续有效的知识资产，例如：[2][3][5]

- 历史案例
- 模式簇
- 共享信号
- 标准排障路径
- 验证动作模板

### 4.3 `fault ontology`

它规定系统中的对象、关系和动作，让系统不只是“搜文本”，而是能在一个稳定语义世界里组织知识和推理。[10][11]

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#F8FBFF", "primaryTextColor": "#111827", "primaryBorderColor": "#2563EB", "lineColor": "#64748B", "secondaryColor": "#EEF5FF", "tertiaryColor": "#F8FAFC", "fontFamily": "PingFang SC, Microsoft YaHei, Arial"}}}%%
flowchart LR
    classDef obj fill:#E8F1FF,stroke:#2563EB,stroke-width:1.8px,color:#0F172A;
    classDef rel fill:#F5F3FF,stroke:#7C3AED,stroke-width:1.8px,color:#0F172A;
    classDef act fill:#ECFDF5,stroke:#059669,stroke-width:1.8px,color:#0F172A;

    subgraph OBJ[对象层 Object Types]
        I[Incident]:::obj
        S[Symptom]:::obj
        E[Evidence]:::obj
        C[ChangeEvent]:::obj
        R[RootCause]:::obj
        RS[Resource]:::obj
        IM[ImpactScope]:::obj
    end

    subgraph REL[关系层 Link Types]
        L1[triggered_by]:::rel
        L2[supports]:::rel
        L3[contradicts]:::rel
        L4[occurs_on]:::rel
        L5[resolved_by]:::rel
        L6[belongs_to_pattern]:::rel
    end

    subgraph ACT[动作层 Action Types]
        A1[check_logs]:::act
        A2[compare_config]:::act
        A3[inspect_change]:::act
        A4[verify_dependency]:::act
        A5[rollback_candidate_change]:::act
        A6[validate_recovery]:::act
    end

    I --> L4 --> RS
    I --> L1 --> C
    S --> L2 --> R
    E --> L2 --> R
    E --> L3 --> R
    R --> L5 --> A2
    R --> L5 --> A4
    R --> L5 --> A5
    I --> L6 --> P[Pattern Cluster]:::obj
    IM --> L2 --> R
```

这页图背后的核心观点是：

> **故障诊断要从“相似文本匹配”升级为“对象、关系、动作的可治理语义系统”。**

这也是这套方案里最值得拔高的部分。

---

## 5. 方案主链路：Memory-native Diagnostic Loop

这条主链路里，检索只是一个中间步骤，不是主角。

真正的主角是：

- state
- memory
- consolidation
- reasoning
- feedback

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#F8FAFC", "primaryTextColor": "#0F172A", "primaryBorderColor": "#0EA5E9", "lineColor": "#64748B", "secondaryColor": "#F0F9FF", "tertiaryColor": "#FFFFFF", "fontFamily": "PingFang SC, Microsoft YaHei, Arial"}}}%%
flowchart LR
    classDef step fill:#F8FBFF,stroke:#0EA5E9,stroke-width:1.8px,color:#0F172A;
    classDef mem fill:#EEF2FF,stroke:#4F46E5,stroke-width:1.8px,color:#0F172A;
    classDef out fill:#ECFDF5,stroke:#16A34A,stroke-width:1.8px,color:#0F172A;

    A[故障快照标准化<br/>incident_snapshot]:::step --> B[诊断特征抽取<br/>products / symptoms / errors / changes]:::step
    B --> C[候选召回<br/>规则 / FTS / 语义 / 模式]:::step
    C --> D[候选案例池]:::step
    D --> E[证据对齐与反证检查]:::step
    E --> F[候选根因排序]:::step
    F --> G[推荐验证动作]:::out
    F --> H[结构化诊断信号]:::out

    WM[LangGraph State / Working Memory<br/>已确认事实 / 已排除项 / 缺失证据]:::mem -. 参与约束 .-> E
    LM[Long-term Memory Infrastructure<br/>Cases / Patterns / Runbooks / Ontology]:::mem -. 提供知识 .-> C
    H -. 结果回写 .-> WM
    H -. consolidation .-> LM
```

这条链路背后最重要的结论是：

> **系统不只是“找到过去”，而是在“利用过去”。**

这也是长期记忆基础设施和普通检索系统的本质差异。

---

## 6. 检索能力在这里怎么放：自然过渡，不喧宾夺主

这一段我只建议轻描淡写地说。

最自然的说法是：

> 既有知识库与检索增强体系，可以视为长期记忆的文档型底座，主要解决“沉淀”和“召回”两个问题；而本方案在其之上补了一层面向故障场景的 Memory Layer，使历史经验能够进一步完成结构化、模式化、状态化和推理化。

换句话说：

- 检索能力仍然重要
- 但它是 `retrieval substrate`
- 不是整个系统的最终抽象

如果要再简化一点，就保留一句：

> **检索负责把历史经验召回进来，Memory Infrastructure 负责把历史经验转化成当前诊断能力。**

写到这里就够了，不需要再把整篇都围着检索转。

---

## 7. 为什么 OpenViking、mem0、Letta、Palantir 这些前沿路线值得提

如果这份材料要“拔高”，这一段一定要有，而且要讲成一个趋势，而不是零散项目盘点。

### mem0

代表的是 **memory layer** 路线：  
把 memory 从框架细节提升为独立层，核心是 `extract / consolidate / retrieve`。[5][6]

### Google ADK / Memory Bank / Always-On Memory Agent

代表的是 **short-term state + long-term memory** 的显式分层路线。  
核心思想是：短期状态和长期记忆应该分别管理，并通过 runtime 串起来；Always-On Memory Agent 则进一步把这种长期记忆能力实现为持续运行、持续整理的后台记忆系统。[3][4][13]

### Letta

代表的是 **stateful agents** 路线：  
Agent 不是一次性执行器，而是带着记忆长期存在的运行体。[7]

### OpenViking

代表的是 **context database / context infrastructure** 路线：  
memory 不只是一些记录，而是和 resources、skills、retrieval 一起被统一管理。[8]

### Graphiti / Zep

代表的是 **temporal knowledge graph** 路线：  
强调时间变化、关系更新、事实有效期，以及图结构对复杂推理的价值。[9]

### Palantir Ontology

代表的是 **enterprise semantic operating layer** 路线：  
不是只定义 schema，而是把对象、关系、动作和治理统一起来，形成真正可以承载业务推理的语义底座。[10][11]

如果把这些前沿路线抽象到一起，会得到下面这个判断：

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#FFFFFF", "primaryTextColor": "#111827", "primaryBorderColor": "#4F46E5", "lineColor": "#7C3AED", "secondaryColor": "#EEF2FF", "tertiaryColor": "#F8FAFC", "fontFamily": "PingFang SC, Microsoft YaHei, Arial"}}}%%
flowchart LR
    classDef hub fill:#EEF2FF,stroke:#4F46E5,stroke-width:2px,color:#0F172A;
    classDef ring1 fill:#E8F1FF,stroke:#2563EB,stroke-width:1.8px,color:#0F172A;
    classDef ring2 fill:#ECFDF5,stroke:#16A34A,stroke-width:1.8px,color:#0F172A;
    classDef ring3 fill:#FFF7ED,stroke:#EA580C,stroke-width:1.8px,color:#0F172A;

    A[mem0<br/>Memory Layer]:::ring1 --> H[Long-term Memory Infrastructure]:::hub
    B[Google ADK / Memory Bank<br/>State + Memory]:::ring1 --> H
    C[Letta<br/>Stateful Runtime]:::ring2 --> H
    D[Graphiti / Zep<br/>Temporal Graph]:::ring2 --> H
    E[OpenViking<br/>Context Database]:::ring3 --> H
    F[Palantir Ontology<br/>Object / Link / Action]:::ring3 --> H
```

这个图想表达的是：

> **今天最前沿的方向，正在把 Memory 从功能模块推向基础设施、运行时和语义底座。**

而当前这个项目，正好站在这个趋势上。

---

## 8. 当前 PoC 的意义：不是页面，而是闭环已经跑通

### 8.1 摄取：历史资料开始进入长期记忆层

![摄取页](./pic/image%20copy.png)

这一页最适合说：

> 历史故障、复盘与排障资料已经不再只是静态文档，而开始被抽取、组织并沉淀为长期诊断记忆。

### 8.2 诊断：历史记忆开始参与当前推理

![诊断页](./pic/image%20copy%202.png)

这一页最适合说：

> 当前故障输入后，系统能够基于历史记忆输出结构化候选根因、支持证据和建议动作，说明历史经验已经真正进入推理现场。

### 8.3 图谱：长期记忆开始形成语义结构

![本体图谱页](./pic/image.png)

这一页最适合说：

> 历史案例已经从“列表”逐步升级为“网络”，模式、信号和分类之间开始形成稳定关系，这意味着系统正在从案例库向诊断语义层演化。

### 8.4 更高层的说法

PoC 真正证明的，不是“能不能做一个页面”，而是下面这件事已经成立：

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#FFFFFF", "primaryTextColor": "#111827", "primaryBorderColor": "#2563EB", "lineColor": "#94A3B8", "secondaryColor": "#F8FAFC", "tertiaryColor": "#F1F5F9", "fontFamily": "PingFang SC, Microsoft YaHei, Arial"}}}%%
flowchart LR
    classDef panel fill:#F8FBFF,stroke:#2563EB,stroke-width:2px,color:#0F172A;
    classDef tag fill:#ECFDF5,stroke:#16A34A,stroke-width:1.2px,color:#14532D;

    P1[历史案例摄取<br/>Ingest]:::panel --> P2[模式整理与本体化<br/>Consolidate]:::panel
    P2 --> P3[当前故障诊断<br/>Diagnose]:::panel
    P3 --> P4[反馈反哺<br/>Update Memory]:::panel

    T1[知识进入长期记忆]:::tag -.-> P1
    T2[案例进入模式层]:::tag -.-> P2
    T3[记忆进入当前推理]:::tag -.-> P3
    T4[经验形成持续闭环]:::tag -.-> P4
```

这才是这套方案最值得汇报的地方。

---

## 9. 最后一句话：怎么把这个东西说得既准又高

如果是偏技术表述，我建议这样说：

> **Historical Incident Memory Agent 是一层面向稳定性场景的 Long-term Diagnostic Memory Infrastructure 在诊断运行时中的智能体化体现。**

如果是偏汇报表述，我建议这样说：

> **我们不是在做一个更大的案例库，也不是在做一个更复杂的检索器，而是在建设一层面向稳定性体系的长期记忆基础设施，让历史故障经验能够持续沉淀、结构化演进，并直接参与当前诊断。**

如果只留一句结尾：

> **知识库解决“有没有经验”，检索解决“能不能找到经验”，而长期记忆基础设施解决“经验能不能真正进入当前判断”。**

---

## 公开参考链接

以下均为公开链接，可直接作为外部参考：

1. LangGraph / LangChain Memory Overview  
   [https://docs.langchain.com/oss/python/langgraph/memory](https://docs.langchain.com/oss/python/langgraph/memory)

2. LlamaIndex Memory Documentation  
   [https://developers.llamaindex.ai/python/framework/module_guides/deploying/agents/memory/](https://developers.llamaindex.ai/python/framework/module_guides/deploying/agents/memory/)

3. Google ADK MemoryService  
   [https://google.github.io/adk-docs/sessions/memory/](https://google.github.io/adk-docs/sessions/memory/)

4. Vertex AI Memory Bank Overview  
   [https://cloud.google.com/vertex-ai/generative-ai/docs/agent-engine/memory-bank/overview](https://cloud.google.com/vertex-ai/generative-ai/docs/agent-engine/memory-bank/overview)

5. mem0 Research  
   [https://mem0.ai/research](https://mem0.ai/research)

6. mem0 GitHub  
   [https://github.com/mem0ai/mem0](https://github.com/mem0ai/mem0)

7. Letta Stateful Agents  
   [https://docs.letta.com/guides/core-concepts/stateful-agents](https://docs.letta.com/guides/core-concepts/stateful-agents)

8. OpenViking GitHub  
   [https://github.com/volcengine/OpenViking](https://github.com/volcengine/OpenViking)

9. Zep / Graphiti Documentation  
   [https://help.getzep.com/graphiti/getting-started/welcome](https://help.getzep.com/graphiti/getting-started/welcome)

10. Palantir Ontology Overview  
    [https://www.palantir.com/docs/foundry/ontology/overview](https://www.palantir.com/docs/foundry/ontology/overview)

11. Palantir Link Types Overview  
    [https://www.palantir.com/docs/foundry/object-link-types/link-types-overview](https://www.palantir.com/docs/foundry/object-link-types/link-types-overview)

12. MemGPT Paper  
    [https://arxiv.org/abs/2310.08560](https://arxiv.org/abs/2310.08560)

13. Google Cloud Always-On Memory Agent  
    [https://github.com/GoogleCloudPlatform/generative-ai/tree/main/gemini/agents/always-on-memory-agent](https://github.com/GoogleCloudPlatform/generative-ai/tree/main/gemini/agents/always-on-memory-agent)
