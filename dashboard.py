import os
import re
import json
import time

import requests
import streamlit as st
import streamlit.components.v1 as components


API_URL = os.getenv("DIAGNOSIS_AGENT_URL", "http://127.0.0.1:8890")
HTTP = requests.Session()
HTTP.trust_env = False

SAMPLE_CASE_TEXT = """发布后 10 分钟内，核心服务出现 5xx 激增。SLB 健康检查连续失败，异常集中于新版本实例，旧版本实例基本正常。控制面未见明显异常。排查后发现 Ingress 配置调整导致探针路径与后端服务映射不一致。"""

SAMPLE_INCIDENT = {
    "title": "发布后服务异常",
    "question": "发布后服务 5xx 激增，SLB 健康检查失败，新版本实例异常。",
    "products": "ACK, SLB, Ingress",
    "symptoms": "5xx 激增\n健康检查失败\n新版本实例异常",
    "recent_changes": "Ingress 配置变更",
    "evidence": "异常集中于新版本实例\n控制面无明显异常",
}


def api_get(path: str):
    response = HTTP.get(f"{API_URL}{path}", timeout=10)
    response.raise_for_status()
    return response.json()


def api_post(path: str, payload: dict | None = None):
    response = HTTP.post(f"{API_URL}{path}", json=payload or {}, timeout=30)
    response.raise_for_status()
    return response.json()


def api_delete(path: str):
    response = HTTP.delete(f"{API_URL}{path}", timeout=10)
    response.raise_for_status()
    return response.json()


def split_multivalue(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"[\n,;；，]+", text or "") if part.strip()]


def fill_ingest_sample() -> None:
    st.session_state["ingest_title"] = "发布后服务异常"
    st.session_state["ingest_raw_text"] = SAMPLE_CASE_TEXT


def fill_diagnosis_sample() -> None:
    for key, value in SAMPLE_INCIDENT.items():
        st.session_state[f"diag_{key}"] = value


def inject_custom_css():
    st.markdown('''
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Noto+Sans+SC:wght@400;500;600&display=swap');
        
        html, body, [class*="css"] {
            font-family: 'Inter', 'Noto Sans SC', sans-serif;
            -webkit-font-smoothing: antialiased;
        }
        
        [data-testid="stMetric"] {
            background-color: var(--secondary-background-color);
            border-radius: 8px;
            padding: 16px 20px;
            border: 1px solid var(--secondary-background-color);
            transition: all 0.2s ease;
        }
        [data-testid="stMetric"]:hover {
            border-color: #cbd5e1;
        }
        
        /* Adapting Tabs */
        .stTabs [data-baseweb="tab-list"] {
            gap: 20px;
            background-color: transparent;
        }
        .stTabs [data-baseweb="tab"] {
            height: 48px;
            background-color: transparent;
            padding: 0 4px;
            font-weight: 500;
            color: var(--text-color);
            opacity: 0.6;
            border: none;
            transition: all 0.2s ease;
        }
        .stTabs [data-baseweb="tab"]:hover {
            opacity: 1;
        }
        .stTabs [aria-selected="true"] {
            background-color: transparent;
            color: var(--text-color);
            opacity: 1;
            border-bottom: 2px solid #334155;
        }
        
        @media (prefers-color-scheme: dark) {
            .stTabs [aria-selected="true"] { border-bottom: 2px solid #e2e8f0; }
            [data-testid="stMetric"]:hover { border-color: #334155; }
        }
        
        .stButton>button {
            border-radius: 6px;
            font-weight: 500;
            transition: transform 0.1s ease;
        }
        .stButton>button:active {
            transform: scale(0.98);
        }
        .stButton>button[kind="primary"] {
            background-color: #0f172a;
            border: none;
            color: white;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }
        @media (prefers-color-scheme: dark) {
            .stButton>button[kind="primary"] {
                background-color: #e2e8f0;
                color: #0f172a;
            }
        }
        
        .streamlit-expanderHeader {
            font-weight: 500;
            border-radius: 6px;
        }
        
        /* Remove default huge top padding of main block */
        .block-container {
            padding-top: 2rem !important;
        }
        </style>
    ''', unsafe_allow_html=True)


def render_knowledge_graph(patterns: list[dict]):
    if not patterns:
        st.info("尚未提取本体模型，图谱为空。")
        return
        
    nodes = []
    edges = []

    root_id = "root"
    nodes.append(
        {
            "id": root_id,
            "label": "Incident Ontology",
            "group": "root",
            "desc": "全局故障本体库中心节点",
            "value": 35,
            "level": 0,
        }
    )

    category_map = {}
    signal_map = {}

    for p in patterns:
        category = p.get("pattern") or "未分类本体"
        if category not in category_map:
            category_id = f"category::{category}"
            category_map[category] = category_id
            short_category = category[:18] + "..." if len(category) > 18 else category
            nodes.append(
                {
                    "id": category_id,
                    "label": short_category,
                    "group": "category",
                    "desc": f"主故障维度。分类: {category}",
                    "value": 24,
                    "level": 1,
                }
            )
            edges.append({"from": root_id, "to": category_id})

        p_id = f"pattern::{p.get('id', len(nodes))}"
        title = p.get("title", "未知模式")
        short_title = title[:15] + "..." if len(title) > 15 else title
        
        nodes.append({
            "id": p_id, 
            "label": short_title, 
            "group": "pattern",
            "desc": p.get("summary", title),
            "value": 18,
            "level": 2,
        })
        edges.append({"from": category_map[category], "to": p_id})
        
        for sig in p.get("signals", []):
            short_sig = sig[:12] + "..." if len(sig) > 12 else sig
            if sig not in signal_map:
                signal_map[sig] = f"signal::{sig}"
                nodes.append({
                    "id": signal_map[sig],
                    "label": short_sig,
                    "group": "signal",
                    "desc": f"特征关联: {sig}",
                    "value": 10,
                    "level": 3,
                })
            edges.append({
                "from": p_id,
                "to": signal_map[sig]
            })
            
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <script type="text/javascript" src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
        <style type="text/css">
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Noto+Sans+SC:wght@400;500;600&display=swap');
            
            #wrapper {{
                position: relative;
                width: 100%;
                height: 550px;
                background-color: #111827; /* Dark theme default */
                border-radius: 8px;
                border: 1px solid #1f2937;
                overflow: hidden;
                transition: background-color 0.3s ease;
            }}
            #mynetwork {{
                width: 100%;
                height: 100%;
            }}
            #sidepanel {{
                position: absolute;
                right: 16px;
                top: 16px;
                width: 260px;
                background: rgba(17, 24, 39, 0.85);
                backdrop-filter: blur(8px);
                -webkit-backdrop-filter: blur(8px);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                padding: 16px;
                color: #f3f4f6;
                font-family: 'Inter', 'Noto Sans SC', sans-serif;
                box-shadow: 0 4px 12px rgba(0,0,0,0.15);
                transition: transform 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275), opacity 0.3s ease;
                transform: translateX(120%);
                opacity: 0;
                pointer-events: none;
            }}
            #sidepanel.active {{
                transform: translateX(0);
                opacity: 1;
                pointer-events: auto;
            }}
            #panel-title {{
                margin: 0 0 10px 0;
                font-size: 15px;
                font-weight: 500;
                color: #ffffff;
                line-height: 1.4;
            }}
            #panel-group {{
                display: inline-block;
                font-size: 10px;
                font-weight: 600;
                padding: 2px 6px;
                border-radius: 4px;
                border: 1px solid #4b5563;
                margin-bottom: 10px;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }}
            #panel-desc {{
                font-size: 12px;
                line-height: 1.5;
                color: #9ca3af;
            }}
            .panel-close {{
                position: absolute;
                top: 12px;
                right: 12px;
                cursor: pointer;
                color: #6b7280;
                font-size: 16px;
            }}
            .panel-close:hover {{
                color: #ffffff;
            }}
            
            @media (prefers-color-scheme: light) {{
                #wrapper {{
                    background-color: #fafafa;
                    border-color: #e5e7eb;
                }}
                #sidepanel {{
                    background: rgba(255, 255, 255, 0.9);
                    border: 1px solid rgba(0, 0, 0, 0.05);
                    box-shadow: 0 4px 12px rgba(0,0,0,0.05);
                    color: #1f2937;
                }}
                #panel-title {{
                    color: #111827;
                }}
                #panel-desc {{
                    color: #4b5563;
                }}
                .panel-close {{
                    color: #9ca3af;
                }}
                .panel-close:hover {{
                    color: #111827;
                }}
            }}
        </style>
    </head>
    <body style="margin: 0; padding: 0;">
        <div id="wrapper">
            <div id="mynetwork"></div>
            <div id="sidepanel">
                <div class="panel-close" onclick="closePanel()">×</div>
                <div id="panel-group">GROUP</div>
                <h3 id="panel-title">Node</h3>
                <div id="panel-desc">Description</div>
            </div>
        </div>
        
        <script type="text/javascript">
            var isDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
            
            var baseFontColor = isDark ? '#d1d5db' : '#4b5563';
            var edgeColor = isDark ? 'rgba(156, 163, 175, 0.2)' : 'rgba(107, 114, 128, 0.15)';
            var shadowOpts = isDark ? 
                 {{ enabled: true, color: 'rgba(0,0,0,0.5)', size: 4, x: 1, y: 1 }} : 
                 {{ enabled: true, color: 'rgba(0,0,0,0.1)', size: 4, x: 1, y: 1 }};

            var nodesData = {json.dumps(nodes)};
            var edgesData = {json.dumps(edges)};
            
            var nodes = new vis.DataSet(nodesData);
            var edges = new vis.DataSet(edgesData);
            var container = document.getElementById('mynetwork');
            var data = {{ nodes: nodes, edges: edges }};
            
            var options = {{
                nodes: {{
                    shape: 'dot',
                    scaling: {{ label: {{ min: 10, max: 18 }} }},
                    font: {{ size: 12, face: 'Inter, Noto Sans SC, sans-serif', color: baseFontColor }},
                    borderWidth: 1.5,
                    shadow: shadowOpts
                }},
                edges: {{
                    width: 1,
                    color: {{ color: edgeColor, highlight: '#6366f1', hover: '#818cf8' }},
                    smooth: {{ type: 'continuous', forceDirection: 'none' }}
                }},
                groups: {{
                    root: {{
                        color: {{ background: '#111827', border: '#4b5563' }},
                        font: {{ size: 14, color: isDark?'#ffffff':'#111827', bold: true }},
                        shadow: shadowOpts
                    }},
                    category: {{
                        color: {{ background: '#6366f1', border: '#4f46e5' }},
                        font: {{ size: 12, color: '#ffffff', bold: true }}
                    }},
                    pattern: {{
                        color: {{ background: '#3b82f6', border: '#2563eb' }},
                        font: {{ size: 11, color: isDark?'#f3f4f6':'#ffffff', bold: true }}
                    }},
                    signal: {{
                        color: {{ background: '#eab308', border: '#ca8a04' }},
                        font: {{ size: 10, color: baseFontColor }}
                    }}
                }},
                layout: {{
                    hierarchical: false
                }},
                physics: {{
                    enabled: true,
                    forceAtlas2Based: {{
                        gravitationalConstant: -50,
                        centralGravity: 0.005,
                        springLength: 100,
                        springConstant: 0.05
                    }},
                    maxVelocity: 30,
                    solver: 'forceAtlas2Based',
                    timestep: 0.35,
                    stabilization: {{ iterations: 150 }}
                }},
                interaction: {{
                    hover: true,
                    tooltipDelay: 300,
                    zoomView: true
                }}
            }};
            
            var network = new vis.Network(container, data, options);
            
            function closePanel() {{
                document.getElementById('sidepanel').classList.remove('active');
            }}
            
            network.on("click", function (params) {{
                if (params.nodes.length > 0) {{
                    var nodeId = params.nodes[0];
                    var node = nodes.get(nodeId);
                    
                    var typeLabel = "节点";
                    var typeColor = "#6b7280";
                    if (node.group === "root") {{ typeLabel = "ROOT 核心"; typeColor = "#374151"; }}
                    else if (node.group === "category") {{ typeLabel = "CATEGORY 类簇"; typeColor = "#6366f1"; }}
                    else if (node.group === "pattern") {{ typeLabel = "PATTERN 模式"; typeColor = "#3b82f6"; }}
                    else if (node.group === "signal") {{ typeLabel = "SIGNAL 特征"; typeColor = "#eab308"; }}
                    
                    var groupBadge = document.getElementById('panel-group');
                    groupBadge.innerText = typeLabel;
                    groupBadge.style.color = typeColor;
                    groupBadge.style.borderColor = typeColor;
                    
                    document.getElementById('panel-title').innerText = node.label || '节点详情';
                    document.getElementById('panel-desc').innerText = node.desc || '暂无描述信息';
                    
                    document.getElementById('sidepanel').classList.add('active');
                }} else {{
                    closePanel();
                }}
            }});
        </script>
    </body>
    </html>
    """
    st.components.v1.html(html_content, height=570)


def load_data():
    try:
        status = api_get("/status")
        memories = api_get("/memories")
        patterns = api_get("/patterns")
        runs = api_get("/runs")
        return status, memories, patterns, runs, True
    except Exception as exc:
        return {"total_memories": 0, "unconsolidated": 0, "consolidations": 0, "total_runs": 0}, [], [], [], False


def show_kv_list(title: str, rows: list[str]) -> None:
    if rows:
        st.markdown(f"**{title}**")
        for row in rows:
            st.markdown(f"- <span style='color: var(--text-color); opacity: 0.8;'>{row}</span>", unsafe_allow_html=True)


def main() -> None:
    st.set_page_config(page_title="Fault Memory Agent", page_icon="✨", layout="wide", initial_sidebar_state="collapsed")
    inject_custom_css()

    status, memories, patterns, runs, backend_ok = load_data()

    # Move metrics to sidebar
    with st.sidebar:
        st.markdown("### 📊 概览")
        st.metric("历史案例", status.get("total_memories", 0))
        st.metric("待清洗", status.get("unconsolidated", 0))
        st.metric("本体特征", status.get("consolidations", 0))
        st.metric("诊断推演次数", status.get("total_runs", 0))

    # Clean Header
    st.title("✨ Fault Memory Agent")
    col1, col2 = st.columns([5, 1])
    with col1:
        st.caption(f"`{API_URL}` · {'🟢 Online' if backend_ok else '🔴 Offline'}")
    with col2:
        if st.button("刷新", use_container_width=True):
            st.rerun()

    if not backend_ok:
        st.error("无法连接到诊断服务。")
        
    tab_diagnose, tab_ingest, tab_consolidate = st.tabs(["🔍 诊断", "📥 数据管道", "🕸️ 本体图谱"])

    with tab_diagnose:
        left, right = st.columns([1, 1], gap="large")
        with left:
            ui_cols = st.columns([4, 1])
            with ui_cols[0]:
                st.markdown("### 📝 新建分析")
            with ui_cols[1]:
                st.button("载入示例", key="btn_diag_sample", use_container_width=True, on_click=fill_diagnosis_sample)
                
            with st.container(border=True):
                title = st.text_input("故障标题", key="diag_title", placeholder="例如: 核心网关 5xx 激增")
                question = st.text_area("详细现象", key="diag_question", height=90, placeholder="描述监控异常或服务影响...")
                
                c1, c2 = st.columns(2)
                with c1:
                    products = st.text_input("涉及组件", key="diag_products", placeholder="如: API Server")
                with c2:
                    symptoms = st.text_area("异常现象", key="diag_symptoms", height=68, placeholder="如: 节点离线")
                
                with st.expander("高级配置", expanded=False):
                    error_codes = st.text_input("错误码", key="diag_error_codes", placeholder="如: ERROR_101")
                    recent_changes = st.text_area("近期变更", key="diag_recent_changes", height=70)
                    evidence = st.text_area("排查证据", key="diag_evidence", height=70)
                    excluded = st.text_area("排除项", key="diag_excluded", height=70)

            enhancement_cols = st.columns(2)
            with enhancement_cols[0]:
                use_llm = st.checkbox("DeepThink", value=True, key="diag_use_llm", help="启用 DeepThink 深度推理模型")
            with enhancement_cols[1]:
                use_rag = st.checkbox("Deep Retrieval", value=True, key="diag_use_rag", help="启用本体 RAG 进行相似召回")

            if st.button("⚡ 开始分析", type="primary", use_container_width=True, disabled=not backend_ok):
                if not title.strip() or not question.strip():
                    st.warning("完整的标题和现象是必需的。")
                else:
                    with st.status("Deep thinking...", expanded=True) as status_msg:
                        st.write("解析故障特征空间...")
                        time.sleep(0.5)
                        st.write("匹配本体图谱...")
                        time.sleep(0.5)
                        
                        result = api_post(
                            "/diagnose",
                            {
                                "question": question.strip(),
                                "incident_snapshot": {
                                    "title": title.strip(),
                                    "products": split_multivalue(products),
                                    "symptoms": split_multivalue(symptoms),
                                    "error_codes": split_multivalue(error_codes),
                                    "recent_changes": split_multivalue(recent_changes),
                                    "evidence": split_multivalue(evidence),
                                    "excluded_hypotheses": split_multivalue(excluded),
                                },
                                "top_k": 3,
                                "use_llm": use_llm,
                                "use_rag": use_rag,
                            },
                        )
                        status_msg.update(label="分析就绪", state="complete", expanded=False)
                        st.session_state["last_diag_result"] = result
                        st.rerun()

        with right:
            st.markdown("### 📊 诊断报告")
            with st.container(border=True):
                result = st.session_state.get("last_diag_result")
                if not result:
                    st.caption("输入故障信息以获取生成的 Root Cause 分析报告。")
                else:
                    st.write(result.get("summary", ""))
                    st.caption(f"Config: DeepThink={result.get('llm_used')} | Deep Retrieval={result.get('rag_used')}")
                    
                    if result.get("pattern_cluster"):
                        st.info(f"关联本体簇: `{result['pattern_cluster']}`")
                        
                    st.divider()
                    
                    for item in result.get("top_hypotheses", []):
                        st.markdown(f"**可能原因 #{item['rank']}** *(Confidence: {item['confidence']})*")
                        st.write(item.get("hypothesis", ""))
                        
                        col_e1, col_e2 = st.columns(2)
                        with col_e1:
                            show_kv_list("支持证据", item.get("supporting_evidence", []))
                        with col_e2:
                            show_kv_list("建议检查", item.get("recommended_checks", []))
                            
                        if item.get("missing_evidence"):
                            show_kv_list("缺失要素", item["missing_evidence"])
                        st.divider()
                        
                    with st.expander("Retrieval Context", expanded=False):
                        if result.get("retrieved_patterns"):
                            st.markdown("**相关本体:**")
                            for pattern in result["retrieved_patterns"]:
                                st.write(f"- `{pattern['title']}`")
                        
                        if result.get("rag_context"):
                            st.markdown("**源数据切片:**")
                            for item in result["rag_context"]:
                                st.markdown(f"> **{item.get('memory_title', '段落')}**: {item.get('chunk_text', '')}")

        st.markdown("<br/>", unsafe_allow_html=True)
        st.markdown("#### 📋 活动记录")
        if not runs:
            st.caption("没有历史分析任务。")
        else:
            run_cols = st.columns(2)
            for idx, run in enumerate(runs[:4]):
                with (run_cols[idx % 2]):
                    with st.container(border=True):
                        st.markdown(f"**#{run['id']} · {run['incident_title']}**")
                        st.caption((run.get("result") or {}).get("summary", "Pending / Failed")[:100] + "...")

    with tab_ingest:
        left_i, right_i = st.columns([1, 1], gap="large")
        with left_i:
            st.markdown("### 📥 摄取历史故障")
            
            with st.container(border=True):
                title = st.text_input("案例名称 *", key="ingest_title")
                raw_text = st.text_area("排查纪要 / 原始长文本 *", key="ingest_raw_text", height=180)
                source = st.text_input("标签来源", value="dashboard", key="ingest_source")
                use_llm = st.checkbox("提取特征结构", value=True, key="ingest_use_llm")
                
                btn_cols = st.columns([1, 1])
                btn_cols[0].button("载入示例", key="btn_ingest_sample", use_container_width=True, on_click=fill_ingest_sample)
                if btn_cols[1].button("导入基础集数据", use_container_width=True, disabled=not backend_ok):
                    res = api_post("/memories/seed")
                    st.success(f"新增 {res.get('inserted', 0)} 条, 丢弃 {res.get('duplicates', 0)} 条重复。")
                    st.rerun()

            if st.button("🚀 执行 Pipeline", type="primary", use_container_width=True, disabled=not backend_ok):
                if not title.strip() or not raw_text.strip():
                    st.warning("输入不完整。")
                else:
                    with st.status("Data pipeline processing...", expanded=True) as status_msg:
                        st.write("提取并清洗文本...")
                        result = api_post(
                            "/ingest",
                            {
                                "title": title.strip(),
                                "raw_text": raw_text.strip(),
                                "source": source.strip() or "dashboard",
                                "use_llm": use_llm,
                            },
                        )
                        status_msg.update(label=f"摄取完毕: {result.get('status')}", state="complete", expanded=False)
                        st.rerun()

        with right_i:
            st.markdown("### 📚 近期摄取记忆")
            if not memories:
                st.caption("还没有数据。")
            else:
                for memory in memories[:6]:
                    with st.container(border=True):
                        st.markdown(f"**{memory['title']}**")
                        tags = []
                        if memory.get('pattern_hint'): tags.append(f"`{memory['pattern_hint']}`")
                        if memory.get('products'): tags.append(f"{' / '.join(memory['products'][:3])}")
                        if tags:
                            st.caption(" | ".join(tags))
                        st.write(memory.get("summary") or memory.get("root_cause") or "解析完成。")

    with tab_consolidate:
        left_pat, right_pat = st.columns([1.5, 1], gap="large")
        with left_pat:
            col_graph, col_btn = st.columns([4, 1])
            col_graph.markdown("### 🧬 故障关联本体")
            with col_btn:
                if st.button("🪄 重建聚类", use_container_width=True, disabled=not backend_ok):
                    with st.status("Re-clustering...", expanded=True) as status_msg:
                        api_post("/consolidate")
                        status_msg.update(label="重构完成", state="complete")
                        st.rerun()
            
            with st.container(border=True):
                render_knowledge_graph(patterns)
                
        with right_pat:
            col_title, col_clean = st.columns([3, 1])
            col_title.markdown("### 🧩 已发现模式")
            with col_clean:
                if st.button("Delete All", type="secondary"):
                    api_delete("/data")
                    st.rerun()
                    
            if not patterns:
                st.caption("暂未构建模式。")
            else:
                for pattern in patterns[:4]:
                    with st.container(border=True):
                        st.markdown(f"**{pattern.get('title', '未知')}**")
                        if pattern.get("pattern"):
                            st.caption(f"分类簇: `{pattern['pattern']}`")
                        st.write(pattern.get("summary", ""))
                        if pattern.get("insight"):
                            st.markdown(f"<small style='color: var(--text-color); opacity: 0.8;'>{pattern.get('insight')}</small>", unsafe_allow_html=True)


if __name__ == "__main__":
    main()
