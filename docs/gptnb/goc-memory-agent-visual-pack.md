# 冰山引擎历史故障记忆智能体：视觉增强图包

这份文件提供了一套适合领导汇报的 Mermaid 图，可直接插入你的方案文档。

---

## 图 1：在冰山引擎多智能体体系中的定位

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

    subgraph ICEBERG[冰山引擎多智能体诊断体系]
        direction LR
        P[计划 / 编排 Agent]:::core --> M[历史故障记忆智能体<br/>Historical Incident Memory Agent]:::highlight
        M --> E[评估 Agent]:::core
        E --> O[统一诊断输出]:::downstream
    end

    M --> K1[长期诊断记忆<br/>Cases / Runbooks / Patterns]:::platform
    M --> K2[工作记忆<br/>Facts / Hypotheses / Gaps]:::platform
    M --> K3[故障本体<br/>Object / Link / Action]:::platform
```

**讲法建议**：这页要强调它不是另起炉灶，而是补齐冰山引擎多智能体体系中的“历史经验推理层”。

---

## 图 2：AI-Native 诊断记忆栈

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#F7FAFF", "primaryTextColor": "#111827", "primaryBorderColor": "#4F46E5", "lineColor": "#64748B", "secondaryColor": "#EEF2FF", "tertiaryColor": "#F8FAFC", "fontFamily": "PingFang SC, Microsoft YaHei, Arial"}}}%%
flowchart TB
    classDef l0 fill:#EEF6FF,stroke:#2563EB,stroke-width:2px,color:#0F172A;
    classDef l1 fill:#F3E8FF,stroke:#7C3AED,stroke-width:2px,color:#0F172A;
    classDef l2 fill:#ECFDF5,stroke:#059669,stroke-width:2px,color:#0F172A;
    classDef l3 fill:#FFF7ED,stroke:#EA580C,stroke-width:2px,color:#0F172A;
    classDef l4 fill:#FFF1F2,stroke:#E11D48,stroke-width:2px,color:#0F172A;
    classDef side fill:#F8FAFC,stroke:#94A3B8,stroke-width:1.2px,color:#334155;

    A[多源故障输入<br/>Incident Snapshot / Alerts / Logs / Metrics / Changes]:::l0 --> B[工作记忆层<br/>Working Memory<br/>事实 / 假设 / 反证 / 缺口]:::l1
    B --> C[长期诊断记忆层<br/>Long-term Diagnostic Memory<br/>Case Cards / Pattern Clusters / Runbooks]:::l2
    C --> D[故障本体层<br/>Fault Ontology<br/>Objects / Links / Actions]:::l3
    D --> E[推理与编排输出层<br/>Diagnostic Signal / Recommended Checks / Similar Cases]:::l4

    X1[mem0: extract / consolidate / retrieve]:::side -. 设计一致性 .-> C
    X2[Gemini / ADK: session-state + memory service]:::side -. 设计一致性 .-> B
    X3[Palantir Ontology: object / link / action]:::side -. 设计一致性 .-> D

    E -. feedback .-> B
    E -. consolidation .-> C
```

**讲法建议**：这一页最适合讲“我们不是做一个功能点，而是在建设 AI-native diagnostic memory layer”。

---

## 图 3：故障本体建模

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

**讲法建议**：这页重点是“从文档知识库升级为可计算的故障本体”。

---

## 图 4：诊断推理闭环

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#F8FAFC", "primaryTextColor": "#0F172A", "primaryBorderColor": "#0EA5E9", "lineColor": "#64748B", "secondaryColor": "#F0F9FF", "tertiaryColor": "#FFFFFF", "fontFamily": "PingFang SC, Microsoft YaHei, Arial"}}}%%
flowchart LR
    classDef step fill:#F8FBFF,stroke:#0EA5E9,stroke-width:1.8px,color:#0F172A;
    classDef mem fill:#EEF2FF,stroke:#4F46E5,stroke-width:1.8px,color:#0F172A;
    classDef out fill:#ECFDF5,stroke:#16A34A,stroke-width:1.8px,color:#0F172A;

    A[故障快照标准化<br/>incident_snapshot]:::step --> B[诊断特征抽取<br/>products / symptoms / error codes / changes]:::step
    B --> C[多路径召回<br/>规则过滤 + FTS + 语义召回 + 模式簇]:::step
    C --> D[候选案例池]:::step
    D --> E[证据对齐与反证检查]:::step
    E --> F[候选根因排序<br/>Top Hypotheses]:::step
    F --> G[下一步验证动作推荐]:::out
    F --> H[结构化诊断信号输出]:::out

    WM[工作记忆<br/>已确认事实 / 已排除项 / 缺失证据]:::mem -. 参与约束 .-> E
    LM[长期诊断记忆<br/>案例 / 模式 / Runbook]:::mem -. 提供知识 .-> C
    H -. 结果回写 .-> WM
    H -. consolidation .-> LM
```

**讲法建议**：强调不是只做检索，而是做“案例召回 + 证据对齐 + 反证检查 + 根因排序”的完整 reasoning loop。

---

## 图 5：POC 验证面

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#FFFFFF", "primaryTextColor": "#111827", "primaryBorderColor": "#2563EB", "lineColor": "#94A3B8", "secondaryColor": "#F8FAFC", "tertiaryColor": "#F1F5F9", "fontFamily": "PingFang SC, Microsoft YaHei, Arial"}}}%%
flowchart LR
    classDef panel fill:#F8FBFF,stroke:#2563EB,stroke-width:2px,color:#0F172A;
    classDef tag fill:#ECFDF5,stroke:#16A34A,stroke-width:1.2px,color:#14532D;

    P1[知识摄入<br/>Knowledge Ingestion<br/><br/>多源案例接入<br/>结构化抽取<br/>Case Card 生成]:::panel --> P2[知识整理<br/>Knowledge Consolidation<br/><br/>模式簇归纳<br/>关系边沉淀<br/>长期记忆治理]:::panel
    P2 --> P3[故障诊断<br/>Incident Diagnosis<br/><br/>相似案例召回<br/>证据对齐<br/>候选根因输出]:::panel

    T1[展示输入能力]:::tag -.-> P1
    T2[展示知识化能力]:::tag -.-> P2
    T3[展示诊断闭环能力]:::tag -.-> P3
```

**讲法建议**：这页非常适合你补真实截图进去，形成“已完成 POC”的直观感受。

---

## 图 6：诊断记忆飞轮

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#FFFFFF", "primaryTextColor": "#111827", "primaryBorderColor": "#4F46E5", "lineColor": "#7C3AED", "secondaryColor": "#EEF2FF", "tertiaryColor": "#F8FAFC", "fontFamily": "PingFang SC, Microsoft YaHei, Arial"}}}%%
flowchart LR
    classDef hub fill:#EEF2FF,stroke:#4F46E5,stroke-width:2px,color:#0F172A;
    classDef ring1 fill:#E8F1FF,stroke:#2563EB,stroke-width:1.8px,color:#0F172A;
    classDef ring2 fill:#ECFDF5,stroke:#16A34A,stroke-width:1.8px,color:#0F172A;
    classDef ring3 fill:#FFF7ED,stroke:#EA580C,stroke-width:1.8px,color:#0F172A;

    A[案例摄入<br/>Ingest]:::ring1 --> B[结构化抽取<br/>Extract]:::ring1
    B --> C[长期记忆沉淀<br/>Consolidate]:::ring2
    C --> D[诊断召回<br/>Retrieve]:::ring2
    D --> E[证据推理<br/>Reason]:::ring3
    E --> F[验证与反馈<br/>Feedback]:::ring3
    F --> C
    C --> H[Diagnostic Memory Flywheel]:::hub
    D --> H
    E --> H
```

**讲法建议**：这页负责抬高格局，强调它不是一次性功能，而是越用越强的 diagnostic memory flywheel。
