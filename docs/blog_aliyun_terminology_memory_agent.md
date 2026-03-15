# 一个 Qwen Always-On Memory Agent 的实现与复盘

## 写在前面

我做这个项目，起点其实很简单：

- 看了 Gemini 的 `always-on-memory-agent`，觉得这个方向很有意思
- 它和目前主流的 memory 方案不太一样，不只是“存一下对话”或者“做个向量检索”
- 我自己后面也确实有一个比较具体的需求：想探索阿里云术语库和实体关系发现这类场景

所以这次实现，既不是单纯复刻 Gemini，也不是为了做一个聊天 demo，而是想认真试一下：

> 如果把 always-on memory 这套思路放到一个更轻量、更适合本地实验和开源迭代的工程实现里，它到底能不能成立？

最终做出来的，是一套用 Python、FastAPI、SQLite、Streamlit 和阿里云百炼 Qwen 跑起来的实验性原型。

这篇文章想讲清楚四件事：

1. 什么是 always-on memory，它和其他常见的 RAG / memory 路线有什么区别？
2. 这个方向为什么值得自己重新实现一版？
3. 这个 Qwen 版本的系统是怎么运行的？
4. 如果后面要把它用于术语库、实体关系发现，这个方向到底值不值得继续做？

## 做这个项目的真正目的

这类项目的目的，不是“做一个能聊天的界面”，而是回答一个更底层的问题：

> Agent 到底能不能拥有长期、可整理、可演化的记忆？

普通聊天系统的问题很明显：

- 上下文是临时的
- 会话结束后，知识基本就散了
- 同一份文档要反复贴
- 跨多天、多文档的关系很难自然沉淀

而 always-on memory 的目标是另一套范式：

- 信息进入系统后不是一次性消费
- 它会被结构化存储
- 它会被定期整理
- 后续回答不只依赖原始内容，也依赖整理后的高层 insight

换句话说，这个项目想验证的是：

> “长期记忆层”能不能成为 Agent 系统里独立存在的一层，而不是每次都临时拼上下文。

## 为什么这个方向值得自己实现一版

原因不是“我也想做一个同款 demo”，而是这个方向本身值得验证，而原版和我想做的事情也并不完全一致。

### 第一，它的思路和常见方案相比有自己的侧重点

现在比较常见的 memory 方案其实很多，我自己也单独整理过一份研究笔记：

- [deep-research-report.md](/Users/zonyyueli/generative-ai/qwen-always-on-memory-agent/docs/references/deep-research-report.md)

里面可以看到，主流路线并不只有一种。比较常见的至少包括：

- 聊天记忆：记住用户偏好、最近几轮对话、少量 profile 信息
- RAG / 检索增强：把内容切块、索引化、在查询时召回相关材料
- 长期记忆层：抽取稳定事实、偏好、事件流，再在后续交互中持续使用
- 图谱或关系型记忆：更关注实体关系、时间演化和多跳连接

而 Gemini 这套 always-on memory 更特别的地方在于，它强调的是：

- 结构化摄取
- 长期保存
- 主动整理
- 让记忆之间逐渐形成关系

所以更准确地说，它不是在否定 RAG，也不是在取代其他 memory 方案，而是在尝试一条更偏“持续摄取 + 主动整理 + 关系形成”的路线。

### 第二，我想把它放到更适合自己实验的栈里

Gemini 那版更像一个参考实现。  
而我自己更想要的是一套：

- 更容易本地跑起来
- 更容易直接改代码和看数据
- 更容易开源整理
- 更适合接入阿里云百炼 / Qwen

- Python 原生实现
- FastAPI 接口
- SQLite 持久化
- Streamlit 前端
- OpenAI-compatible 接口调用 Qwen

这条路线不一定更“高级”，但更适合做快速验证。

### 第三，我确实有一个具体需求可以拿它来验证

我后面确实有一个明确的需求：  
想做阿里云术语库，并进一步探索实体关系发现。

这类场景天然需要：

- 中文文档知识沉淀
- 术语提取
- 实体之间的关系发现

这决定了我需要的不只是“聊天时记住一些偏好”，而是更偏下面这套能力：

- 文档摄取
- 结构化记忆
- 多文档整理
- 后续评测与人工复核

### 第四，自己实现一次，本身就是验证

一个系统如果只能在原始作者的栈里成立，那它的可迁移性其实是存疑的。

重做的价值就在这里：

- 如果换模型、换编排方式、换前端、换存储后还成立，说明核心思想是稳的
- 如果一换环境就失效，说明原来的价值可能更多来自特定实现，而不是方法本身

所以这次重做，本质上是在尝试回答：

> always-on memory 这套方法，是否具有跨模型、跨框架、跨工程实现的生命力。

## always-on memory 和其他常见方案，差别到底在哪

很多人第一次看到这个项目，会下意识把它归到 RAG 里。这个理解不算错，但也不够准确。

更稳妥的说法应该是：

- RAG 是一个很大的范畴，本身并不简单
- memory 方案也已经很多样了
- 这个项目只是其中一种实验性尝试

我这里并不想把 RAG 简化成一个很窄的东西，也不想把 memory 说成只有一条路。  
我真正想表达的是：**这个项目当前更强调“结构化摄取、长期保存、主动整理和关系连接”这几个环节。**

```mermaid
flowchart LR
    A["RAG"] --> A1["切块"]
    A1 --> A2["Embedding / Index"]
    A2 --> A3["Query 时检索 Top-K"]
    A3 --> A4["拼接上下文回答"]

    B["Always-On Memory"] --> B1["摄取内容"]
    B1 --> B2["生成结构化记忆"]
    B2 --> B3["定期整理未整理记忆"]
    B3 --> B4["生成 insight / connections"]
    B4 --> B5["后续回答时同时使用记忆与整理结果"]
```

如果只做一个很粗略的对比，可以这样理解：

- 很多 RAG 系统更强调“如何把相关材料找回来并组装进上下文”
- 这类 always-on memory 尝试更强调“如何让知识在系统里持续沉淀，并逐渐形成结构”

这两类能力在真实系统里经常是要并存的。  
所以这篇文章最准确的表述不是“RAG 和 memory 二选一”，而是：

> 这是一个偏 always-on memory 方向的实验性实现，它当前关注的是长期沉淀和整理机制，而不是把所有主流 memory 方案都覆盖一遍。

## 先看一眼整体工作流

如果把这套系统压缩成一张图，它大致是这样运转的：

```mermaid
flowchart LR
    A["新文档 / 新笔记"] --> B["摄取"]
    B --> C["结构化 memory"]
    C --> D["定时整理"]
    D --> E["connections + insight"]
    E --> F["查询 / 验证 / 人工复核"]
```

这张图有两个关键点：

- 内容不是“进来就结束”，而是会继续参与整理
- 输出不是只有答案，还包括可回看的结构化痕迹

## 当前这版 Qwen Memory Agent 长什么样

整体架构很简单，没有引入过重的依赖。

```mermaid
flowchart TD
    A["输入源<br/>文本 / Markdown / PDF / 图片 / URL"] --> B["摄取层<br/>Qwen 结构化抽取"]
    B --> C["SQLite memories"]
    C --> D["整理层 consolidation"]
    D --> E["SQLite consolidations"]
    D --> F["回写 memory connections"]
    C --> G["查询层"]
    E --> G
    F --> G
    G --> H["FastAPI API"]
    H --> I["Streamlit Dashboard"]
```

核心模块分别是：

- [service.py](/Users/zonyyueli/generative-ai/qwen-always-on-memory-agent/memory_agent/service.py)：摄取、整理、查询编排
- [db.py](/Users/zonyyueli/generative-ai/qwen-always-on-memory-agent/memory_agent/db.py)：SQLite 数据层
- [api.py](/Users/zonyyueli/generative-ai/qwen-always-on-memory-agent/memory_agent/api.py)：HTTP API
- [watcher.py](/Users/zonyyueli/generative-ai/qwen-always-on-memory-agent/memory_agent/watcher.py)：收件箱监听和定时整理
- [dashboard.py](/Users/zonyyueli/generative-ai/qwen-always-on-memory-agent/dashboard.py)：中文 Dashboard

## 摄取阶段到底存了什么

每次摄取内容后，系统并不是简单把原文塞进数据库。

它会先调用模型生成一条结构化 memory，大致包含：

- `raw_text`
- `summary`
- `entities`
- `topics`
- `importance`
- `content_hash`

也就是说，存储层里放的不是“纯文本块”，而是“原文 + 对原文的解释”。

这一层很关键，因为它决定了系统后续看到的是：

- 一坨没结构的文本

还是：

- 一个带实体、主题、摘要的记忆对象

可以把摄取过程理解成这样：

```mermaid
flowchart LR
    A["原始文档"] --> B["LLM Extract"]
    B --> C["summary"]
    B --> D["entities"]
    B --> E["topics"]
    B --> F["importance"]
    C --> G["memory record"]
    D --> G
    E --> G
    F --> G
    A --> G
```

如果换成更贴近工程实现的视角，摄取链路是这样：

```mermaid
sequenceDiagram
    participant User as 用户 / 文件
    participant API as FastAPI / Dashboard
    participant S as MemoryService
    participant LLM as Qwen
    participant DB as SQLite

    User->>API: 提交文本 / 上传文件
    API->>S: ingest_text / ingest_file
    S->>LLM: 结构化抽取
    LLM-->>S: summary / entities / topics / importance
    S->>DB: 写入 memory
    DB-->>S: memory_id
    S-->>API: stored / duplicate
```

## “整理”机制做了什么

整理是这个项目最像 always-on memory 的地方。

系统会周期性拿出一批还没有整理过的 memories，交给模型做 consolidation。  
这一步不会产生“新的原始知识”，而是尝试产生：

- 跨条目的总结
- 高层 insight
- 记忆之间的连接关系

例如，它可能识别出：

- 某几篇内容都属于阿里云网络基础概念
- 某两条记忆分别描述了同一架构的两个侧面
- 某几个术语在不同文档里形成上下游关系

整理后会落两类数据：

1. 一条 consolidation 记录
2. 每条 memory 上新增的 `connections`

```mermaid
flowchart LR
    M1["Memory 21<br/>VPC"] --> C["Consolidation Run"]
    M2["Memory 22<br/>Region / Zone"] --> C
    M3["Memory 23<br/>ALB / SLB"] --> C
    C --> S["summary"]
    C --> I["insight"]
    C --> R["connections"]
    R --> M1
    R --> M2
    R --> M3
```

从数据库视角看，整理前后大概发生的是这件事：

```mermaid
flowchart TD
    A["memories<br/>consolidated = 0"] --> B["挑出一批未整理记忆"]
    B --> C["LLM consolidation"]
    C --> D["写入 consolidations 表"]
    C --> E["更新 memories.connections"]
    C --> F["把 memories.consolidated 置为 1"]
```

## 整理之后，结果为什么没有“明显变强”

这个问题我自己也专门排查过。

答案是：**整理会影响结果，但当前版本的影响偏辅助型，不是决定性改变。**

原因主要有三层。

### 1. 查询逻辑没有因为整理而重写

当前查询还是：

- 取最近的一批 memories
- 再加上 consolidations
- 一起交给模型回答

也就是说，整理没有带来新的召回机制。  
它只是让 prompt 里多了一层“总结过的高层信息”。

### 2. 整理更像关系增强，不是检索增强

现在的 consolidation 更偏：

- 帮 memory 建 connections
- 生成 insight

它还没有做到：

- 标准化实体
- 统一别名
- 重排查询候选
- 强化术语级检索

所以你会感觉它“有帮助”，但不是“质变”。

### 3. 单点问题本来就不太依赖整理

如果你问的是：

- ECS 是什么
- Region 和 Zone 什么关系

单篇文档本来就能答出来，整理前后差异自然有限。

整理更适合的问题是：

- 这几篇文档之间共同的架构主题是什么
- 某个术语和哪些概念反复一起出现
- 多个实体之间可能存在什么关系

也就是说，整理更擅长“跨条目综合”，不擅长“单点事实强化”。

如果把“为什么体感没那么明显”单独画出来，会更直观：

```mermaid
flowchart LR
    A["整理前"] --> A1["最近 memories"]
    A1 --> A2["直接回答"]

    B["整理后"] --> B1["最近 memories"]
    B --> B2["consolidation insight"]
    B1 --> B3["一起交给模型"]
    B2 --> B3
    B3 --> B4["回答稍微更有全局感"]
```

也就是说，当前版本是“加了一层辅助信息”，还不是“重写了整个 retrieval / reasoning 路径”。

## 这件事为什么仍然值得做

虽然整理的收益目前还偏弱，但它并不意味着这条路线没价值。

相反，它至少提示了一件重要的事：

> Memory 系统的价值不只在“存下来”，还在“能不能逐渐形成结构”。

当前版本至少初步说明了三件事：

- 信息可以被稳定摄取和持久化
- 记忆之间可以形成轻量关系线索
- 系统可以围绕“术语是否抽对、关系是否找对”搭出验证闭环

这对早期 PoC 来说已经是有价值的信号。

因为 PoC 阶段最怕的不是“不够完美”，而是“根本不知道有没有价值”。

## 当前前端长什么样

Dashboard 现在已经做成中文界面，包含：

- 摄取
- 查询
- 记忆库
- 验证

首页截图如下：

![Qwen Always-On Memory Agent Dashboard](assets/dashboard-home.png)

这张图主要展示的是基础工作台，包括：

- 左侧控制面板
- 记忆统计
- 手动写入
- 示例知识内容
- 文件上传入口

查询页截图如下：

![Qwen Always-On Memory Agent Query](assets/dashboard-query.png)

这一页更偏“结果消费层”，主要用来观察：

- 当前记忆是否足以回答问题
- consolidation 有没有给回答增加整体视角
- 回答到底更像“问答”，还是更像“基于记忆的摘要”

记忆库页截图如下：

![Qwen Always-On Memory Agent Memory Bank](assets/dashboard-memory-bank.png)

这一页的价值在于，它把原本看不见的记忆对象显式暴露出来了。你能直接看到：

- 每条记忆的来源
- 摘要
- 主题
- 实体
- 连接数
- 是否已经被整理过

验证页截图如下：

![Qwen Always-On Memory Agent Validation](assets/dashboard-validation.png)

这一页是我后来认为最重要的一部分，因为它把“这个项目好像挺有意思”变成了“这个项目到底值不值得继续做”的评审流程。

如果把前端对应到系统职责，大概是这样：

```mermaid
flowchart LR
    A["摄取页"] --> A1["把信息放进记忆"]
    B["查询页"] --> B1["验证当前回答能力"]
    C["记忆库页"] --> C1["查看记忆与 connections"]
    D["验证页"] --> D1["跑测试用例 + 评测"]
```

## 为什么我把“阿里云术语库”放到后面讲

这是一个定位问题。

如果一开始就把文章写成“我要做阿里云术语库，所以做了这个项目”，读者很容易误解成：

- 这只是一个垂直需求驱动的定制工具

但更准确的表述应该是：

- 这个项目首先是在验证 always-on memory 这套方法
- 阿里云术语库只是一个非常具体、非常有代表性的应用场景

也就是说，顺序应该是：

1. 先讲通用问题
2. 再讲方法
3. 再讲为什么这个方法适合某个具体场景

这样文章会更像一篇技术复盘，而不是项目需求说明。

## 那么，阿里云术语库为什么是一个合适的验证场景

虽然它不应该出现在文章开头，但它确实是一个很好的案例。

原因在于，这个场景天然需要三件事：

- 术语提取
- 关系发现
- 长期沉淀

比如：

- `ECS`
- `VPC`
- `Region`
- `Zone`
- `SLB`
- `ALB`
- `RAM`
- `STS`

这些概念并不只是“定义一下就结束”，它们之间往往还存在：

- 属于
- 依赖
- 部署于
- 连接到
- 授权给

这就使它很适合用来验证：

- 结构化记忆有没有实际价值
- consolidation 能不能提供关系线索
- 后续是否值得往实体关系库方向继续演化

## 当前验证流程怎么设计

为了避免“看起来很炫，但不知道是否真的有用”，我把验证流程收敛成三个核心问题：

1. **术语是否抽对**
2. **关系是否找对**
3. **是否值得入库**

对应的验证流程是：

```mermaid
flowchart TD
    A["选择内置测试文档<br/>或输入自定义 URL"] --> B["抓取正文"]
    B --> C["导入记忆库"]
    C --> D["执行整理"]
    D --> E["运行验证问答"]
    E --> F["自动评分"]
    F --> G["人工复核"]
    G --> H["判断是否继续作为候选方案"]
```

这里有一个很关键的设计：  
测试用例不是只显示“系统输出了什么”，而是分成三层。

```mermaid
flowchart LR
    A["预期答案<br/>成功标准 / 预期实体 / 预期关系"] --> D["评测结论"]
    B["实际输出<br/>memory_id / summary / entities / status"] --> D
    C["自动评分 + 人工复核"] --> D
```

这样页面里你就能明确区分：

- 什么是事先期望
- 什么是系统真实输出
- 什么是最后的判断

如果把这个评测设计再抽象一点，它其实是在回答三个连续问题：

```mermaid
flowchart LR
    A["术语抽取对了吗"] --> B["关系线索对了吗"]
    B --> C["这份结果值不值得保留"]
```

## 这个项目现在最适合被当成什么

我当前的判断是：

它现在最适合被当成：

- 一个常驻记忆原型
- 一个结构化文档摄取器
- 一个术语与关系线索发现器
- 一个可验证的 PoC 工作台

它暂时还不适合被当成：

- 最终术语图谱底座
- 完整知识图谱系统
- 高置信度关系数据库

这不是否定，而是分阶段判断。

如果一个系统在 PoC 阶段就想同时做到：

- 强检索
- 强图谱
- 强标准化
- 强交互

最后通常只会得到一个复杂但不稳的东西。

## 下一步应该往哪里走

如果沿着这条路线继续推进，我认为最值得做的不是继续堆界面，而是补三类能力：

### 1. 更强的 retrieval

当前 query 还是偏“最近记忆 + consolidation”的模式。  
后面无论是 FTS 还是向量检索，都值得补上。

### 2. 真正的实体与关系结构化

从：

- `entities`
- `connections`

进一步走向：

- `entity table`
- `entity_aliases`
- `relations`
- `relation_evidence`

### 3. 更正式的评测

PoC 现在已经能跑，但后面如果要严肃推进，应该引入更标准的指标，例如：

- 术语抽取的 Precision / Recall / F1
- 关系抽取的 triple-level Precision / Recall / F1
- 文档级关系评测

如果把后续演化路线画出来，大概会是这样：

```mermaid
flowchart LR
    A["当前 PoC<br/>memory + consolidation"] --> B["补 retrieval<br/>FTS / embedding"]
    B --> C["实体标准化<br/>alias / canonical term"]
    C --> D["关系结构化<br/>entity-relation-evidence"]
    D --> E["术语库 / 关系图谱"]
```

## 最后的结论

Gemini 已经做过一版 always-on memory，并不意味着重做没有意义。

恰恰相反，重做的价值在于：

- 验证这套方法是否可迁移
- 验证它在不同模型和工程栈下是否仍然成立
- 验证它是否能在更具体的中文知识场景里继续生长

这次 Qwen 版本给我的结论是：

> always-on memory 不是一个只能在原版 demo 里成立的想法，它确实可以被迁移、被简化、被重新组织，并继续产生价值。

当然，它现在还不是最终答案。  
但它已经是一个足够好的开始。
