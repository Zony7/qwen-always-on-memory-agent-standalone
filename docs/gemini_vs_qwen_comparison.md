# Gemini 原版实现 vs 当前 Qwen 版本：区别与联系

## 1. 先说结论

这两个项目不是“两个完全不同的东西”，也不是“一个简单换模型的复制品”。

更准确地说：

- 当前 Qwen 版本继承了 Gemini 原项目的核心产品思想
- 但在工程实现上做了比较明显的替换

所以它们的关系应该理解成：

> Qwen 版本是基于 Gemini `always-on-memory-agent` 思路做的一次 Python / 百炼 / 更易开源维护的重实现。

## 2. 两者最核心的共同点

### 2.1 产品目标一致

两个项目都在解决同一个问题：

- Agent 没有长期记忆
- 单轮上下文无法承担长期信息沉淀
- 只做 RAG 不够，因为 RAG 更偏被动检索

因此两者都把“记忆”定义成：

- 可持续存储
- 可主动整理
- 可再次查询
- 可形成连接关系

这不是一个普通问答系统，而是一个“always-on memory layer”。

### 2.2 三段式工作流一致

两边都有这三个核心动作：

1. `ingest`
2. `consolidate`
3. `query`

也就是说，系统生命周期都不是：

- 输入 -> 直接回答

而是：

- 输入 -> 记忆化 -> 后台整理 -> 查询时再利用

这是最本质的联系。

### 2.3 数据组织思想一致

虽然代码实现不同，但存储思路基本对齐：

- 原始内容
- 摘要
- 实体
- 主题
- 重要性
- 连接关系
- consolidation 结果

这说明 Qwen 版本并没有背离原项目的记忆模型，只是在工程层面做了约束和增强。

### 2.4 都使用轻量本地存储

两者都没有默认接入向量数据库。

都选择：

- SQLite 作为记忆存储层

这是一种很明确的取舍：

- 先做出一个低成本、低依赖、能持续跑的记忆系统
- 而不是一开始就引入复杂基础设施

## 3. 最大的不同点：实现方式

### 3.1 Gemini 原版基于 ADK

原项目里最核心的实现风格是：

- `IngestAgent`
- `ConsolidateAgent`
- `QueryAgent`
- `Orchestrator`

它把整个系统组织成一个 agent network。

优点是：

- 结构看起来很像“多 agent 协作”
- 角色边界在 prompt 层很清楚

但它也带来一些问题：

- 强依赖 Google ADK
- 更偏 Gemini / Google 生态
- 对后续开源维护者来说，理解门槛更高
- 测试和调试更多依赖 agent 运行时

### 3.2 当前 Qwen 版本基于 Service Layer

Qwen 版本里我把同样的职责改成了更直接的代码编排：

- `LLMClient` 负责模型调用
- `MemoryService` 负责业务流程
- `MemoryDB` 负责存储
- `watcher` 负责后台任务
- `FastAPI` 负责接口

换句话说：

- Gemini 原版是“Agent orchestrates tools”
- Qwen 版是“Python service orchestrates model + db”

这样改的原因不是因为 ADK 思路错，而是因为你当前的目标更适合这种实现：

- Python
- Qwen / 百炼
- 准备开源
- 希望可维护、可测试、可替换

## 4. 模型接入方式的区别

### Gemini 原版

底层依赖：

- Google ADK
- Gemini 模型
- ADK Runner / Session Service

模型调用和 agent 编排深度耦合。

### Qwen 当前版

底层依赖：

- 百炼 OpenAI 兼容接口
- `openai` Python SDK

这意味着 Qwen 版的模型层更薄：

- 只是调用 chat completion
- 只是要求输出 JSON 或文本
- 不依赖一个特定的 agent framework

这使得后续替换模型更容易。

例如后面如果你要改成：

- 更高配的 Qwen 模型
- 别的 OpenAI-compatible provider

理论上只需要改 `LLMClient`。

## 5. 多模态能力的区别

### Gemini 原版更激进

它宣称支持：

- 文本
- 图片
- 音频
- 视频
- PDF

而且 ingest 逻辑就是按 Gemini 多模态能力设计的。

### 当前 Qwen 版更保守

当前已经实现：

- 文本
- 图片
- PDF

当前未实现：

- 音频
- 视频

这是我刻意做的收缩，不是忘了做。

原因很简单：

- 你要求的是一个后续准备开源的 Python 项目
- 首版更需要“核心链路稳定”
- 而不是“功能列表看起来最大”

音频和视频如果要认真做，通常需要单独补：

- 转写
- 抽帧
- 分段
- 大文件处理
- 成本控制

所以 Qwen 版现在选择先把高价值输入类型跑稳。

## 6. 结构化约束的区别

### Gemini 原版

虽然也有明确 prompt，但整体上更依赖模型“自然地”完成工具调用和结构抽取。

这有一个特点：

- 写起来很顺
- 但结构稳定性更依赖模型发挥

### Qwen 当前版

我对模型输出做了更强的 JSON 约束。

例如：

- `structured_extract` 要求返回 `summary/entities/topics/importance`
- `consolidate` 要求返回 `summary/insight/connections`

这带来的变化是：

- 结果更易校验
- 出错更容易定位
- 更利于测试

代价是：

- prompt 更“工程化”
- 灵活性略低

这是一个典型的工程权衡。

## 7. 去重策略的区别

### Gemini 原版

原版主要通过 `processed_files` 记录文件路径，避免 watcher 重复处理同一路径。

问题是：

- 同内容换个文件名，仍然会重复进入系统
- API 文本没有同等强度的去重

### Qwen 当前版

新增了 `content_hash`：

- 文本按标准化文本 hash
- 文件按字节流 hash

这意味着：

- 同样内容多次输入，不会无限堆积
- 更接近“真正的长期记忆系统”

这是 Qwen 版相对原版的一个实际增强点。

## 8. Query 安全性的区别

### Gemini 原版

查询逻辑更纯：

- 读 memories
- 读 consolidations
- 让模型生成答案

这种方式很干净，但如果模型回答失真，系统没有额外保护层。

### Qwen 当前版

我在真实测试里碰到过一个问题：

- 数据库里已经有 memory
- 模型却回答“没有记忆”

因此当前版本增加了查询保护：

- prompt 里明确禁止这种回答
- 如果模型仍输出明显错误内容，系统会自动降级为基于存储数据生成摘要

所以在 query 这件事上，Qwen 版比原版更防御性。

这不是理论优化，而是基于真实测试结果加上的。

## 9. 接口层的区别

### Gemini 原版

后端：

- `aiohttp`

前端：

- Streamlit

### Qwen 当前版

后端：

- FastAPI

前端：

- Streamlit

这里的关键变化是后端框架。

为什么改成 FastAPI：

- 更常见
- 文档生态更成熟
- 更适合后续补测试和开源维护
- 对 Python 开发者更友好

所以这部分可以理解为：

- 前端交互模型保持接近
- 后端服务框架换成更主流的工程选项

## 10. 测试能力的区别

### Gemini 原版

原项目更偏“可运行 demo”。

它的强项是：

- 概念很清晰
- 演示效果好

但默认并没有配好针对核心逻辑的本地自动化测试。

### Qwen 当前版

我补了 `tests/test_smoke.py`，用 fake LLM 覆盖：

- ingest
- duplicate
- ingest_file
- consolidate
- query
- clear
- query fallback

这意味着当前版本更容易做：

- 回归测试
- CI
- 后续重构

这也是它更适合作为开源起点的原因之一。

## 11. 为什么说它们是“有继承关系”的，而不是“完全重写无关”

因为 Qwen 版并不是凭空重新发明了一个 memory agent。

它明显保留了 Gemini 原项目的这些核心设计思想：

- always-on memory
- ingest / consolidate / query 三段式
- SQLite 持久化
- consolidation 作为核心价值
- Dashboard 作为人工交互入口
- file watcher 作为后台摄取入口

如果没有原项目，这一版不会长成现在这个样子。

所以从思想来源上，它和原项目有非常直接的继承关系。

## 12. 为什么又不能说它只是“改个模型名”

因为真正变化的东西很多：

- 框架从 ADK 改成纯 Python service orchestration
- 后端从 `aiohttp` 改成 FastAPI
- 模型接入从 Gemini 改成百炼 OpenAI 兼容
- 结构化输出约束变强
- 去重逻辑更完善
- query 增加了容错保护
- 补上了测试
- 多模态范围有意收缩

这些变化已经超过了“简单迁移”的范围。

所以更准确的描述应该是：

> 这是一份保留原设计哲学、但对工程实现做了系统性替换的版本。

## 13. 当前 Qwen 版相对 Gemini 原版的优点

### 优点 1：更适合开源维护

- 技术栈更直接
- 依赖更少
- 模块边界更好理解

### 优点 2：更容易测试

- Service 层可单测
- LLM 可 fake
- 回归成本低

### 优点 3：去重更可靠

- `content_hash` 是明确增强

### 优点 4：查询更稳

- 增加了错误回答降级保护

## 14. 当前 Qwen 版相对 Gemini 原版的不足

### 不足 1：多模态覆盖没原版广

原版覆盖到音频 / 视频设想更完整。

### 不足 2：少了 ADK 风格的“Agent 感”

如果你更喜欢“多 agent 协作”这种表达方式，原版更有那个味道。

### 不足 3：UI 还没有完全复制原版细节

虽然 Dashboard 的信息架构已经接近，但视觉和局部交互还不是逐像素复刻。

## 15. 哪个更适合你现在的目标

如果你的目标是：

- 研究一个有意思的 Gemini agent demo
- 学习 ADK 风格的多 agent 编排

那原版更直接。

如果你的目标是：

- 用阿里云百炼 / Qwen
- 用 Python 做一个可继续扩展的项目
- 之后准备开源

那当前这个 Qwen 版本更适合。

## 16. 最后一句总结

Gemini 原版更像一个很漂亮、概念非常强的“产品原型”。

当前 Qwen 版更像一个围绕这个原型做的“第一版可开源工程实现”。

它们的联系在于：

- 核心产品哲学相同

它们的区别在于：

- 实现路径和工程取舍不同
