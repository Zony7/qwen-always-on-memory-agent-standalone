import os
import csv
import json
import re
import subprocess
import time
from pathlib import Path
from typing import Optional

import requests
import streamlit as st
from bs4 import BeautifulSoup


AGENT_URL = os.getenv("MEMORY_AGENT_URL", "http://localhost:8890")
INBOX_DIR = Path(os.getenv("MEMORY_INBOX_DIR", "./inbox"))
APP_DIR = Path(__file__).resolve().parent
VALIDATION_DIR = APP_DIR / "validation"
VALIDATION_MANIFEST = VALIDATION_DIR / "first_batch_import_manifest.csv"
VALIDATION_CANDIDATES = VALIDATION_DIR / "aliyun_candidate_docs.csv"
IMPORT_RESULTS = VALIDATION_DIR / "import_results.csv"
RAW_DOCS_DIR = VALIDATION_DIR / "raw_docs"
SCORING_SHEET = VALIDATION_DIR / "scoring_sheet.csv"
CUSTOM_CASES = VALIDATION_DIR / "custom_cases.csv"

UPLOAD_EXTENSIONS = [
    "txt", "md", "json", "csv", "log", "xml", "yaml", "yml",
    "png", "jpg", "jpeg", "gif", "webp", "bmp",
    "pdf",
]

SAMPLE_TEXTS = [
    {
        "title": "医疗知识库示例",
        "category": "临床知识",
        "summary": "包含慢性肾病、CKD 分期、eGFR、RAAS 抑制剂、SGLT2 抑制剂等专业术语。",
        "text": (
            "慢性肾病（CKD）患者管理要点：根据 KDIGO 指南，CKD 需结合估算肾小球滤过率"
            "（eGFR）与尿白蛋白/肌酐比（UACR）进行分层评估。对于伴 2 型糖尿病且"
            "UACR 升高的患者，除标准降压治疗外，应优先评估是否适合使用 SGLT2 抑制剂，"
            "以降低肾功能恶化和心血管事件风险。若患者同时存在高钾血症风险或双侧肾动脉狭窄，"
            "则在启用 ACEI 或 ARB 等 RAAS 抑制剂前需要强化实验室监测。门诊随访建议记录："
            "血压、eGFR、血钾、HbA1c、UACR、合并用药以及既往急性肾损伤（AKI）史。"
        ),
    },
    {
        "title": "医院内部运营备忘",
        "category": "院内流程",
        "summary": "偏内部知识，覆盖 DRG、PACS、LIS、病案首页、医保控费等术语。",
        "text": (
            "院内运营协调会结论：影像科、检验科和病案室需要统一数据回传时效，"
            "确保 PACS、LIS 与 HIS 在 T+1 之前完成结构化同步，以降低病案首页编码滞后对"
            "DRG 分组和医保结算的影响。下季度重点是推进高值耗材台账与手术麻醉系统的对齐，"
            "并建立围手术期抗菌药物使用的处方点评机制。信息科负责梳理接口字段字典，"
            "医务部负责制定异常病案抽检规则，财务条线需要监控 CMI 波动与科室次均费用。"
        ),
    },
    {
        "title": "公司内部技术路线",
        "category": "研发规划",
        "summary": "偏企业内部知识，覆盖 MCP、RAG、feature flag、灰度发布、SLO 等术语。",
        "text": (
            "平台研发周会纪要：现阶段 AI 工作台的总体架构分为三层，分别是 Model Gateway、"
            "Tool Runtime 和 Memory Service。Model Gateway 负责统一管理 Qwen、DeepSeek 和"
            "第三方 OpenAI-compatible provider；Tool Runtime 基于 MCP 协议做工具注册、鉴权"
            "与审计；Memory Service 负责长期上下文沉淀。下个里程碑要完成的事项包括："
            "1）引入 feature flag 支持灰度发布；2）为 RAG 召回链路增加 trace id；"
            "3）把线上可用性指标从简单成功率升级为 SLO 视角的 p95 延迟与错误预算；"
            "4）补充 agent 任务回放能力，便于分析 hallucination 与 tool misuse。"
        ),
    },
    {
        "title": "法务与合规备忘",
        "category": "公司知识",
        "summary": "偏管理与合规知识，覆盖 DPIA、PII、最小化原则、审计日志、数据保留期等术语。",
        "text": (
            "合规评审结论：面向企业客户提供的智能助手若处理员工邮箱、CRM 记录或工单系统数据，"
            "必须先完成数据流梳理和 DPIA 评估，明确 PII 字段分类、处理目的、保留期限与删除策略。"
            "默认策略应采用最小化原则，仅保留完成任务所需的上下文摘要，不落原始敏感附件；"
            "若因审计需要保留操作记录，日志中必须包含用户标识、工具调用类型、时间戳、结果状态和"
            "脱敏后的对象标识。法务要求在商业化前补齐客户侧数据隔离说明、子处理者清单和"
            "越权访问告警机制。"
        ),
    },
]


def api_get(path: str):
    try:
        response = requests.get(f"{AGENT_URL}{path}", timeout=30)
        response.raise_for_status()
        return response.json()
    except Exception as exc:
        st.error(f"后端服务不可达：{exc}")
        return None


def api_post(path: str, data: Optional[dict] = None):
    try:
        response = requests.post(f"{AGENT_URL}{path}", json=data or {}, timeout=90)
        response.raise_for_status()
        return response.json()
    except Exception as exc:
        st.error(f"请求后端失败：{exc}")
        return None


def api_delete(path: str):
    try:
        response = requests.delete(f"{AGENT_URL}{path}", timeout=30)
        response.raise_for_status()
        return response.json()
    except Exception as exc:
        st.error(f"删除失败：{exc}")
        return None


def save_uploaded_files(uploaded_files):
    INBOX_DIR.mkdir(parents=True, exist_ok=True)
    saved = []
    for uploaded_file in uploaded_files:
        target = INBOX_DIR / uploaded_file.name
        if target.exists():
            saved.append((uploaded_file.name, "exists"))
            continue
        target.write_bytes(uploaded_file.getvalue())
        saved.append((uploaded_file.name, "saved"))
    return saved


def read_csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def write_csv_rows(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", value)
    value = re.sub(r"-+", "-", value).strip("-")
    return value or "doc"


def fetch_url_text(url: str) -> str:
    response = requests.get(
        url,
        timeout=60,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
            )
        },
    )
    response.raise_for_status()
    response.encoding = response.apparent_encoding or response.encoding
    soup = BeautifulSoup(response.text, "html.parser")

    for selector in [
        "script",
        "style",
        "noscript",
        "header",
        "footer",
        "nav",
        ".toc-container",
        ".right-side",
        ".nav-wrapper",
        ".breadcrumb",
        ".helpful-area",
    ]:
        for node in soup.select(selector):
            node.decompose()

    candidates = []
    for selector in [
        "main",
        "article",
        ".markdown-body",
        ".article",
        ".doc-content",
        ".content-wrapper",
        ".content",
        ".topic-content",
        "body",
    ]:
        for node in soup.select(selector):
            text = node.get_text("\n", strip=True)
            if len(text) > 600:
                candidates.append(text)
        if candidates:
            break

    text = max(candidates, key=len) if candidates else soup.get_text("\n", strip=True)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def next_custom_doc_id(rows: list[dict]) -> str:
    numbers = []
    for row in rows:
        doc_id = row.get("doc_id", "")
        if doc_id.startswith("CUSTOM-"):
            try:
                numbers.append(int(doc_id.split("-")[1]))
            except (IndexError, ValueError):
                continue
    next_number = max(numbers, default=0) + 1
    return f"CUSTOM-{next_number:03d}"


def save_custom_case(
    title: str,
    url: str,
    success_criteria: str,
    expected_entities: str,
    expected_relations: str,
    domain: str,
) -> dict:
    rows = read_csv_rows(CUSTOM_CASES)
    doc_id = next_custom_doc_id(rows)
    raw_text = fetch_url_text(url)
    RAW_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"custom-{doc_id}-{slugify(title)}.md"
    file_path = RAW_DOCS_DIR / filename
    file_path.write_text(
        "\n".join(
            [
                f"# {title}",
                "",
                f"- doc_id: {doc_id}",
                f"- domain: {domain}",
                f"- url: {url}",
                "",
                "## 正文",
                "",
                raw_text,
                "",
            ]
        ),
        encoding="utf-8",
    )

    row = {
        "batch_order": f"C{len(rows) + 1}",
        "doc_id": doc_id,
        "priority": "CUSTOM",
        "domain": domain,
        "title": title,
        "url": url,
        "expected_focus": success_criteria or "自定义验证文档",
        "success_criteria": success_criteria or "观察术语抽取与关系发现效果",
        "expected_entities": expected_entities,
        "expected_relations": expected_relations,
        "path": str(file_path.relative_to(APP_DIR)),
    }
    rows.append(row)
    write_csv_rows(
        CUSTOM_CASES,
        rows,
        [
            "batch_order",
            "doc_id",
            "priority",
            "domain",
            "title",
            "url",
            "expected_focus",
            "success_criteria",
            "expected_entities",
            "expected_relations",
            "path",
        ],
    )
    return row


def upsert_import_result(row: dict, result: dict) -> None:
    rows = read_csv_rows(IMPORT_RESULTS)
    index = {item["doc_id"]: item for item in rows if item.get("doc_id")}
    memory = result.get("memory") or {}
    index[row["doc_id"]] = {
        "doc_id": row["doc_id"],
        "title": row["title"],
        "path": row.get("path", ""),
        "status": result.get("status", ""),
        "memory_id": memory.get("id", ""),
        "summary": memory.get("summary", ""),
        "raw_result": json.dumps(result, ensure_ascii=False),
    }
    write_csv_rows(
        IMPORT_RESULTS,
        sorted(index.values(), key=lambda item: item["doc_id"]),
        ["doc_id", "title", "path", "status", "memory_id", "summary", "raw_result"],
    )


def run_local_command(args: list[str]) -> tuple[bool, str]:
    try:
        completed = subprocess.run(
            args,
            cwd=APP_DIR,
            check=False,
            capture_output=True,
            text=True,
        )
        output = (completed.stdout or "") + ("\n" + completed.stderr if completed.stderr else "")
        return completed.returncode == 0, output.strip()
    except Exception as exc:
        return False, str(exc)


def reset_validation_files() -> None:
    for path in [IMPORT_RESULTS, SCORING_SHEET, CUSTOM_CASES]:
        if path.exists():
            path.unlink()


def render_stat_cards(stats: dict):
    columns = st.columns(4)
    labels = [
        ("记忆总数", stats.get("total_memories", 0)),
        ("未整理记忆", stats.get("unconsolidated", 0)),
        ("整理次数", stats.get("consolidations", 0)),
        ("已处理文件", stats.get("processed_files", 0)),
    ]
    for column, (label, value) in zip(columns, labels):
        column.markdown(
            f"""
            <div class="stat-card">
                <div class="stat-label">{label}</div>
                <div class="stat-number">{value}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_memory_card(memory: dict):
    importance = float(memory.get("importance", 0.5))
    border = "#4ade80" if importance >= 0.7 else "#f59e0b" if importance >= 0.4 else "#64748b"
    entities = memory.get("entities", [])
    topics = memory.get("topics", [])
    connections = memory.get("connections", [])
    source = memory.get("source") or "未知来源"
    created_at = str(memory.get("created_at", "")).replace("T", " ")[:19]

    st.markdown(
        f"""
        <div style="border-left:4px solid {border}; padding:14px 16px; margin:10px 0;
        background: rgba(255,255,255,0.03); border-radius: 0 12px 12px 0;">
            <div style="display:flex; justify-content:space-between; gap:16px; align-items:center;">
                <div style="font-weight:700; color:#f8fafc;">记忆 #{memory["id"]}</div>
                <div style="font-size:12px; color:#94a3b8;">{created_at} | {source}</div>
            </div>
            <div style="margin-top:8px; color:#cbd5e1; line-height:1.55;">{memory["summary"]}</div>
            <div style="margin-top:10px; display:flex; flex-wrap:wrap; gap:6px;">
                {''.join(f'<span class="topic-chip">{topic}</span>' for topic in topics)}
                {''.join(f'<span class="entity-chip">{entity}</span>' for entity in entities[:6])}
            </div>
            <div style="margin-top:10px; font-size:12px; color:#64748b;">
                重要度={importance:.2f} | 连接数={len(connections)} | 已整理={memory.get("consolidated")}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sample_card(sample: dict, index: int):
    preview = sample["text"][:180] + ("..." if len(sample["text"]) > 180 else "")
    st.markdown(
        f"""
        <div class="sample-card">
            <div class="sample-kicker">{sample["category"]}</div>
            <div class="sample-title">{sample["title"]}</div>
            <div class="sample-summary">{sample["summary"]}</div>
            <div class="sample-preview">{preview}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.expander("展开查看完整示例"):
        st.write(sample["text"])
    return st.button("使用这个示例", key=f"sample-use-{index}", use_container_width=True)


def render_validation_card(row: dict):
    fetched = any(RAW_DOCS_DIR.glob(f"{row['batch_order']}-{row['doc_id']}-*.md"))
    fetched_label = "已抓取" if fetched else "未抓取"
    st.markdown(
        f"""
        <div class="sample-card">
            <div class="sample-kicker">{row["domain"]} · {row["priority"]}</div>
            <div class="sample-title">{row["title"]}</div>
            <div class="sample-summary">{row["expected_focus"]}</div>
            <div class="sample-preview">抓取状态：{fetched_label}<br>成功标准：{row["success_criteria"]}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.expander("展开查看文档地址和说明"):
        st.write(f"doc_id: {row['doc_id']}")
        st.write(f"url: {row['url']}")
        st.write(f"success_criteria: {row['success_criteria']}")


def build_scoring_index(rows: list[dict]) -> dict[str, dict]:
    return {row["doc_id"]: row for row in rows if row.get("doc_id")}


def build_index(rows: list[dict], key: str) -> dict[str, dict]:
    return {row[key]: row for row in rows if row.get(key)}


def render_test_case_card(
    manifest_row: dict,
    candidate_row: Optional[dict],
    result_row: Optional[dict],
    scoring_row: Optional[dict],
):
    fetched = any(RAW_DOCS_DIR.glob(f"{manifest_row['batch_order']}-{manifest_row['doc_id']}-*.md"))
    fetched_label = "已抓取" if fetched else "未抓取"
    import_status = (result_row or {}).get("status", "未导入")
    memory_id = (result_row or {}).get("memory_id", "-")
    keep_candidate = (scoring_row or {}).get("keep_as_candidate_yes_no", "-")
    entity_score = (scoring_row or {}).get("entity_extraction_score_1_to_5", "-")
    relation_score = (scoring_row or {}).get("relation_signal_score_1_to_5", "-")
    expected_entities = (candidate_row or {}).get("expected_entities", "")
    expected_relations = (candidate_row or {}).get("expected_relations", "")
    actual_summary = (result_row or {}).get("summary", "")
    actual_status = import_status
    actual_notes = (scoring_row or {}).get("reviewer_notes", "")
    major_errors = (scoring_row or {}).get("major_errors", "")
    actual_entities = []
    if result_row and result_row.get("raw_result"):
        try:
            raw = json.loads(result_row["raw_result"])
            actual_entities = (raw.get("memory") or {}).get("entities") or []
        except Exception:
            actual_entities = []
    keep_text = "是" if keep_candidate == "yes" else "否" if keep_candidate == "no" else "-"

    st.markdown(
        f"""
        <div class="sample-card">
            <div class="sample-kicker">用例 {manifest_row["batch_order"]} · {manifest_row["priority"]} · {manifest_row["domain"]}</div>
            <div class="sample-title">{manifest_row["title"]}</div>
            <div class="sample-summary">{manifest_row["expected_focus"]}</div>
            <div class="sample-preview">
                抓取状态：{fetched_label}<br>
                导入状态：{import_status}<br>
                memory_id：{memory_id}<br>
                术语正确性：{entity_score} / 5<br>
                关系正确性：{relation_score} / 5<br>
                是否值得入库：{keep_text}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.expander("查看：预期答案 / 实际输出 / 评测结果"):
        score_cols = st.columns(3)
        score_cols[0].metric("术语正确性", f"{entity_score} / 5")
        score_cols[1].metric("关系正确性", f"{relation_score} / 5")
        score_cols[2].metric("值得入库", keep_text)

        st.markdown("#### 预期答案")
        st.code(
            "\n".join(
                [
                    f"doc_id: {manifest_row['doc_id']}",
                    f"url: {manifest_row['url']}",
                    f"成功标准: {manifest_row['success_criteria']}",
                    f"预期实体: {expected_entities or '未配置'}",
                    f"预期关系: {expected_relations or '未配置'}",
                ]
            )
        )

        st.markdown("#### 实际输出")
        st.write(f"导入状态：{actual_status}")
        st.write(f"memory_id：{memory_id}")
        if actual_entities:
            st.write("实际抽到的实体：")
            st.write(" / ".join(actual_entities))
        st.write("实际摘要：")
        st.write(actual_summary or "暂无实际输出")

        st.markdown("#### 评测结果")
        st.write(f"主要问题：{major_errors or '无'}")
        st.write(f"评审备注：{actual_notes or '暂无评审备注'}")


def upsert_scoring_row(doc_id: str, title: str, values: dict) -> None:
    rows = read_csv_rows(SCORING_SHEET)
    index = build_scoring_index(rows)
    existing = index.get(
        doc_id,
        {
            "doc_id": doc_id,
            "title": title,
            "entity_extraction_score_1_to_5": "",
            "relation_signal_score_1_to_5": "",
            "readability_score_1_to_5": "",
            "helpfulness_for_term_bank_1_to_5": "",
            "major_errors": "",
            "keep_as_candidate_yes_no": "",
            "reviewer_notes": "",
        },
    )
    existing.update(values)
    index[doc_id] = existing
    ordered_rows = sorted(index.values(), key=lambda item: item["doc_id"])
    write_csv_rows(
        SCORING_SHEET,
        ordered_rows,
        [
            "doc_id",
            "title",
            "entity_extraction_score_1_to_5",
            "relation_signal_score_1_to_5",
            "readability_score_1_to_5",
            "helpfulness_for_term_bank_1_to_5",
            "major_errors",
            "keep_as_candidate_yes_no",
            "reviewer_notes",
        ],
    )


def main():
    st.set_page_config(
        page_title="Qwen 常驻记忆 Agent",
        page_icon="🧠",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.markdown(
        """
        <style>
        .stApp {
            background:
                radial-gradient(circle at top left, rgba(30, 41, 59, 0.9), rgba(2, 6, 23, 1) 38%),
                linear-gradient(180deg, #020617 0%, #0f172a 100%);
            color: #e2e8f0;
        }
        .stTextArea textarea, .stTextInput input {
            background: rgba(15, 23, 42, 0.85) !important;
            color: #e2e8f0 !important;
            border: 1px solid rgba(148, 163, 184, 0.18) !important;
        }
        .stat-card {
            background: linear-gradient(135deg, rgba(15,23,42,0.92), rgba(30,41,59,0.72));
            border: 1px solid rgba(148,163,184,0.14);
            border-radius: 16px;
            padding: 18px;
            min-height: 112px;
        }
        .stat-label {
            font-size: 12px;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #94a3b8;
        }
        .stat-number {
            margin-top: 10px;
            font-size: 36px;
            font-weight: 700;
            color: #f8fafc;
        }
        .topic-chip, .entity-chip {
            border-radius: 999px;
            padding: 4px 10px;
            font-size: 11px;
            display: inline-flex;
            align-items: center;
        }
        .topic-chip {
            background: rgba(14, 165, 233, 0.18);
            color: #7dd3fc;
        }
        .entity-chip {
            background: rgba(251, 191, 36, 0.16);
            color: #fde68a;
        }
        .hero {
            text-align:center;
            padding: 8px 0 18px 0;
        }
        .hero-title {
            margin: 0;
            font-size: 38px;
            font-weight: 800;
            color: #f8fafc;
        }
        .hero-subtitle {
            margin: 8px auto 0 auto;
            max-width: 720px;
            color: #94a3b8;
            line-height: 1.6;
        }
        .sample-card {
            background:
                linear-gradient(160deg, rgba(15, 23, 42, 0.95), rgba(30, 41, 59, 0.84)),
                radial-gradient(circle at top right, rgba(14, 165, 233, 0.12), transparent 40%);
            border: 1px solid rgba(148, 163, 184, 0.16);
            border-radius: 18px;
            padding: 16px;
            min-height: 212px;
            box-shadow: 0 12px 30px rgba(2, 6, 23, 0.28);
        }
        .sample-kicker {
            display: inline-block;
            font-size: 11px;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #67e8f9;
            background: rgba(8, 145, 178, 0.16);
            border: 1px solid rgba(103, 232, 249, 0.18);
            border-radius: 999px;
            padding: 4px 10px;
        }
        .sample-title {
            margin-top: 12px;
            font-size: 20px;
            font-weight: 700;
            color: #f8fafc;
        }
        .sample-summary {
            margin-top: 8px;
            color: #cbd5e1;
            line-height: 1.6;
            font-size: 13px;
        }
        .sample-preview {
            margin-top: 12px;
            color: #94a3b8;
            line-height: 1.7;
            font-size: 13px;
        }
        .workflow-card {
            background: linear-gradient(135deg, rgba(15,23,42,0.86), rgba(30,41,59,0.64));
            border: 1px solid rgba(148,163,184,0.14);
            border-radius: 16px;
            padding: 16px;
            min-height: 132px;
        }
        .workflow-step {
            font-size: 12px;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #67e8f9;
        }
        .workflow-title {
            margin-top: 8px;
            color: #f8fafc;
            font-size: 18px;
            font-weight: 700;
        }
        .workflow-body {
            margin-top: 8px;
            color: #94a3b8;
            line-height: 1.6;
            font-size: 13px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    stats = api_get("/status") or {}
    memories = api_get("/memories") or []

    with st.sidebar:
        st.markdown("### 控制面板")
        st.caption(f"后端地址：`{AGENT_URL}`")
        st.caption(f"收件箱目录：`{INBOX_DIR}`")
        if st.button("刷新", use_container_width=True):
            st.rerun()
        if st.button("执行整理", use_container_width=True):
            with st.spinner("正在整理记忆..."):
                result = api_post("/consolidate")
            if result:
                st.success(result.get("status", "done"))
                st.rerun()
        if st.button("清空全部记忆", use_container_width=True):
            result = api_post("/clear")
            if result:
                st.warning(f"已清空 {result.get('memories_deleted', 0)} 条记忆")
                st.rerun()

    st.markdown(
        """
        <div class="hero">
            <div style="font-size:56px;">🧠</div>
            <h1 class="hero-title">Qwen 常驻记忆 Agent</h1>
            <div class="hero-subtitle">
                一个常驻运行的记忆层，持续摄取、整理、连接并查询你的信息。
                后端使用 Qwen + 百炼 OpenAI 兼容接口，前端体验对齐 Gemini 原始版本。
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_stat_cards(stats)
    st.markdown("")

    tab_ingest, tab_query, tab_memory, tab_validation = st.tabs(["📥 摄取", "🔍 查询", "🧠 记忆库", "🧪 验证"])

    with tab_ingest:
        st.subheader("把信息放进记忆")
        text = st.text_area(
            "输入文本",
            height=180,
            placeholder="粘贴笔记、文档、想法、会议纪要、研究摘要等内容...",
            label_visibility="collapsed",
        )

        if st.button("写入记忆", type="primary", use_container_width=True):
            if text.strip():
                with st.spinner("正在摄取文本..."):
                    start = time.time()
                    result = api_post("/ingest", {"text": text, "source": "dashboard"})
                if result:
                    elapsed = time.time() - start
                    st.success(f"处理完成，用时 {elapsed:.1f}s")
                    memory = result.get("memory")
                    if memory:
                        render_memory_card(memory)
                    else:
                        st.json(result)
            else:
                st.warning("请先输入一些文本。")

        st.markdown("")
        st.caption("下面是更长、更专业的示例内容，可以直接一键写入记忆。")
        sample_columns = st.columns(2)
        for index, sample in enumerate(SAMPLE_TEXTS):
            with sample_columns[index % 2]:
                use_sample = render_sample_card(sample, index)
                if use_sample:
                    with st.spinner("正在摄取示例内容..."):
                        result = api_post("/ingest", {"text": sample["text"], "source": sample["title"]})
                    if result:
                        st.success(sample["title"])
                        memory = result.get("memory")
                        if memory:
                            render_memory_card(memory)

        st.markdown("---")
        st.subheader("上传文件到收件箱")
        uploaded_files = st.file_uploader(
            "上传文件",
            type=UPLOAD_EXTENSIONS,
            accept_multiple_files=True,
            label_visibility="collapsed",
        )
        if uploaded_files:
            for filename, status in save_uploaded_files(uploaded_files):
                if status == "saved":
                    st.success(f"{filename} 已保存到 inbox，后台会很快自动摄取。")
                else:
                    st.warning(f"{filename} 已经存在于 inbox。")

    with tab_query:
        st.subheader("向记忆提问")
        question = st.text_input(
            "问题",
            placeholder="我最近关于 AI Agent 和记忆系统记录了什么？",
            label_visibility="collapsed",
        )
        if st.button("开始查询", use_container_width=True):
            if question.strip():
                with st.spinner("正在查询记忆..."):
                    start = time.time()
                    result = api_post("/query", {"question": question})
                if result:
                    elapsed = time.time() - start
                    st.success(f"回答完成，用时 {elapsed:.1f}s")
                    st.markdown(result.get("answer", ""))
            else:
                st.warning("请先输入问题。")

    with tab_memory:
        st.subheader("记忆库")
        if not memories:
            st.info("当前还没有存储任何记忆。")
        else:
            for memory in memories:
                render_memory_card(memory)
                col1, col2 = st.columns([6, 1])
                with col1:
                    with st.expander(f"查看记忆 #{memory['id']} 的原始文本"):
                        st.text(memory.get("raw_text", ""))
                with col2:
                    if st.button("删除", key=f"delete-{memory['id']}", use_container_width=True):
                        result = api_delete(f"/memories/{memory['id']}")
                        if result:
                            st.warning(f"已删除记忆 #{memory['id']}")
                            st.rerun()

    with tab_validation:
        st.subheader("阿里云术语库 PoC 验证")
        st.caption("你现在要验证的，不是页面能不能跑，而是这套方案能不能正确识别阿里云术语，并找到术语之间的关系。")

        manifest_rows = read_csv_rows(VALIDATION_MANIFEST)
        candidate_rows = read_csv_rows(VALIDATION_CANDIDATES)
        custom_case_rows = read_csv_rows(CUSTOM_CASES)
        result_rows = read_csv_rows(IMPORT_RESULTS)
        scoring_rows = read_csv_rows(SCORING_SHEET)
        scoring_index = build_scoring_index(scoring_rows)
        candidate_index = build_index(candidate_rows + custom_case_rows, "doc_id")
        result_index = build_index(result_rows, "doc_id")
        all_case_rows = manifest_rows + custom_case_rows
        fetched_count = len(list(RAW_DOCS_DIR.glob("*.md")))
        current_status = api_get("/status") or {}

        top_cols = st.columns(4)
        top_cols[0].metric("测试用例总数", len(all_case_rows))
        top_cols[1].metric("已抓取正文文件", fetched_count)
        top_cols[2].metric("导入结果条数", len(result_rows))
        top_cols[3].metric("已执行整理次数", current_status.get("consolidations", 0))

        st.markdown("### 评审标准")
        standard_cols = st.columns(3)
        standard_cols[0].markdown(
            """
            <div class="workflow-card">
                <div class="workflow-step">核心标准 A</div>
                <div class="workflow-title">术语是否抽对</div>
                <div class="workflow-body">重点看文档里的核心产品名、组件名、概念名是否被识别出来，是否漏掉关键术语。</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        standard_cols[1].markdown(
            """
            <div class="workflow-card">
                <div class="workflow-step">核心标准 B</div>
                <div class="workflow-title">关系是否找对</div>
                <div class="workflow-body">重点看实体之间的依赖、属于、部署、连接、授权、集成等关系是否能被发现。</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        standard_cols[2].markdown(
            """
            <div class="workflow-card">
                <div class="workflow-step">核心标准 C</div>
                <div class="workflow-title">是否值得入库</div>
                <div class="workflow-body">重点看这份输出是否真能帮你建设术语库，而不是只有泛泛摘要。</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("### 步骤 1：准备与导入")
        limit = st.selectbox("本轮操作范围", options=[2, 4, 6, 8, 10, 12], index=2)
        control_cols = st.columns(4)

        if control_cols[0].button("1. 新一轮验证", use_container_width=True):
            api_post("/clear")
            reset_validation_files()
            st.success("已清空记忆和验证结果。")
            st.rerun()

        if control_cols[1].button("2. 抓取文档", use_container_width=True):
            with st.spinner("正在抓取官方文档..."):
                ok, output = run_local_command(
                    [
                        str(APP_DIR / ".venv" / "bin" / "python"),
                        "scripts/fetch_validation_docs.py",
                        "--limit",
                        str(limit),
                        "--overwrite",
                    ]
                )
            if ok:
                st.success("抓取完成")
                st.code(output or "抓取完成，无额外输出。")
                st.rerun()
            else:
                st.error("抓取失败")
                st.code(output)

        if control_cols[2].button("3. 导入文档", use_container_width=True):
            with st.spinner("正在批量导入到记忆服务..."):
                ok, output = run_local_command(
                    [
                        str(APP_DIR / ".venv" / "bin" / "python"),
                        "scripts/import_validation_batch.py",
                        "--limit",
                        str(limit),
                        "--agent-url",
                        AGENT_URL,
                    ]
                )
            if ok:
                st.success("导入完成")
                st.code(output or "导入完成，无额外输出。")
                st.rerun()
            else:
                st.error("导入失败")
                st.code(output)

        if control_cols[3].button("4. 执行整理", use_container_width=True):
            with st.spinner("正在整理导入后的记忆..."):
                result = api_post("/consolidate")
            if result:
                st.success(f"整理结果：{result.get('status', 'done')}")
                st.json(result)
                st.rerun()

        st.markdown("")
        st.markdown("### 自定义链接测试")
        st.caption("如果你不想只看内置 12 篇，可以在这里直接贴阿里云官方链接，把它加入当前验证流程。")
        custom_cols = st.columns(2)
        custom_title = custom_cols[0].text_input("文档标题", placeholder="例如：什么是云数据库 RDS", key="custom-title")
        custom_domain = custom_cols[1].selectbox(
            "领域",
            options=["compute", "network", "storage", "iam", "lb", "container", "database", "security", "other"],
            index=6,
            key="custom-domain",
        )
        custom_url = st.text_input(
            "文档链接",
            placeholder="https://help.aliyun.com/zh/...",
            key="custom-url",
        )
        custom_focus = st.text_input(
            "成功标准/关注点",
            placeholder="例如：能抽出 RDS、主实例、只读实例、地域、VPC，并识别实例与网络的关系",
            key="custom-focus",
        )
        custom_entities = st.text_area(
            "预期实体（可选，用分号分隔）",
            placeholder="RDS;主实例;只读实例;VPC;Region",
            key="custom-entities",
            height=100,
        )
        custom_relations = st.text_area(
            "预期关系（可选，用分号分隔）",
            placeholder="主实例|属于|RDS;只读实例|从属于|主实例;RDS|部署于|Region",
            key="custom-relations",
            height=100,
        )
        if st.button("添加并导入这篇自定义文档", use_container_width=True):
            if not custom_title.strip() or not custom_url.strip():
                st.warning("请至少填写文档标题和文档链接。")
            else:
                with st.spinner("正在抓取并导入自定义文档..."):
                    custom_row = save_custom_case(
                        title=custom_title.strip(),
                        url=custom_url.strip(),
                        success_criteria=custom_focus.strip(),
                        expected_entities=custom_entities.strip(),
                        expected_relations=custom_relations.strip(),
                        domain=custom_domain,
                    )
                    import_result = api_post("/ingest", {"file_path": str((APP_DIR / custom_row["path"]).resolve())})
                    if import_result:
                        upsert_import_result(custom_row, import_result)
                st.success("自定义测试用例已加入并完成导入。")
                st.rerun()

        st.markdown("---")
        st.markdown("### 步骤 2：统一测试问题")
        validation_question = st.text_input(
            "验证问题",
            value="根据当前导入的阿里云文档，总结核心术语，并说明这些实体之间有哪些关系。",
            key="validation_question",
        )
        q_cols = st.columns(2)
        if q_cols[0].button("5. 运行验证问答", use_container_width=True):
            with st.spinner("正在基于当前记忆执行验证问答..."):
                query_result = api_post("/query", {"question": validation_question})
            if query_result:
                st.success("验证问答已完成")
                st.markdown(query_result.get("answer", ""))
        if q_cols[1].button("6. 自动评分", use_container_width=True):
            with st.spinner("正在自动评分..."):
                ok, output = run_local_command(
                    [
                        str(APP_DIR / ".venv" / "bin" / "python"),
                        "scripts/auto_score_validation.py",
                    ]
                )
            if ok:
                st.success("自动评分完成")
                st.code(output or "自动评分完成。")
                st.rerun()
            else:
                st.error("自动评分失败")
                st.code(output)

        st.markdown("---")
        st.markdown("### 步骤 3：测试用例")
        st.caption("每个测试用例都显式关联到预期实体、预期关系、导入结果和评分结果。")
        validation_columns = st.columns(2)
        for index, row in enumerate(all_case_rows):
            with validation_columns[index % 2]:
                render_test_case_card(
                    row,
                    candidate_index.get(row["doc_id"]),
                    result_index.get(row["doc_id"]),
                    scoring_index.get(row["doc_id"]),
                )

        st.markdown("---")
        st.markdown("### 步骤 4：人工测评")
        if not result_rows:
            st.info("先完成导入，再对每篇文档进行测评。")
        else:
            for row in result_rows:
                existing = scoring_index.get(
                    row["doc_id"],
                    {
                        "entity_extraction_score_1_to_5": "3",
                        "relation_signal_score_1_to_5": "3",
                        "helpfulness_for_term_bank_1_to_5": "3",
                        "major_errors": "",
                        "keep_as_candidate_yes_no": "yes",
                        "reviewer_notes": "",
                    },
                )
                with st.expander(f"{row['doc_id']} · {row['title']}"):
                    st.caption(f"memory_id: {row['memory_id']} | status: {row['status']}")
                    st.write(row["summary"])
                    c1, c2, c3 = st.columns(3)
                    entity_score = c1.selectbox(
                        "术语是否抽对",
                        options=[1, 2, 3, 4, 5],
                        index=max(int(existing["entity_extraction_score_1_to_5"] or 3) - 1, 0),
                        key=f"entity-score-{row['doc_id']}",
                    )
                    relation_score = c2.selectbox(
                        "关系是否找对",
                        options=[1, 2, 3, 4, 5],
                        index=max(int(existing["relation_signal_score_1_to_5"] or 3) - 1, 0),
                        key=f"relation-score-{row['doc_id']}",
                    )
                    helpfulness_score = c3.selectbox(
                        "是否值得入库",
                        options=[1, 2, 3, 4, 5],
                        index=max(int(existing["helpfulness_for_term_bank_1_to_5"] or 3) - 1, 0),
                        key=f"helpfulness-score-{row['doc_id']}",
                    )
                    keep_candidate = st.radio(
                        "是否保留为候选文档",
                        options=["yes", "no"],
                        horizontal=True,
                        index=0 if (existing.get("keep_as_candidate_yes_no") or "yes") == "yes" else 1,
                        key=f"keep-candidate-{row['doc_id']}",
                    )
                    major_errors = st.text_area(
                        "主要问题",
                        value=existing.get("major_errors", ""),
                        key=f"major-errors-{row['doc_id']}",
                        height=90,
                    )
                    reviewer_notes = st.text_area(
                        "评审备注",
                        value=existing.get("reviewer_notes", ""),
                        key=f"reviewer-notes-{row['doc_id']}",
                        height=120,
                    )
                    if st.button("保存这条测评", key=f"save-score-{row['doc_id']}", use_container_width=True):
                        upsert_scoring_row(
                            row["doc_id"],
                            row["title"],
                            {
                                "entity_extraction_score_1_to_5": str(entity_score),
                                "relation_signal_score_1_to_5": str(relation_score),
                                "readability_score_1_to_5": existing.get("readability_score_1_to_5", "3"),
                                "helpfulness_for_term_bank_1_to_5": str(helpfulness_score),
                                "major_errors": major_errors,
                                "keep_as_candidate_yes_no": keep_candidate,
                                "reviewer_notes": reviewer_notes,
                            },
                        )
                        st.success("已保存测评结果")
                        st.rerun()

        st.markdown("---")
        st.markdown("### 步骤 5：测评汇总与结论")
        scored_rows = [
            row for row in read_csv_rows(SCORING_SHEET)
            if row.get("entity_extraction_score_1_to_5")
        ]
        if not scored_rows:
            st.info("当前还没有已保存的测评结果。")
        else:
            def avg(key: str) -> float:
                values = [int(item[key]) for item in scored_rows if item.get(key)]
                return round(sum(values) / len(values), 2) if values else 0.0

            keep_count = len([row for row in scored_rows if row.get("keep_as_candidate_yes_no") == "yes"])
            entity_avg = avg("entity_extraction_score_1_to_5")
            relation_avg = avg("relation_signal_score_1_to_5")
            helpfulness_avg = avg("helpfulness_for_term_bank_1_to_5")
            summary_cols = st.columns(4)
            summary_cols[0].metric("已评分文档", len(scored_rows))
            summary_cols[1].metric("术语正确性均分", entity_avg)
            summary_cols[2].metric("关系正确性均分", relation_avg)
            summary_cols[3].metric("建议保留数", keep_count)
            st.caption(f"评分结果已保存到 `{SCORING_SHEET}`")

            if entity_avg >= 3.5 and helpfulness_avg >= 3.5 and keep_count >= max(1, len(scored_rows) // 2):
                preliminary = "当前项目值得继续作为阿里云术语库候选方案推进。"
            elif entity_avg >= 3.0:
                preliminary = "当前项目适合作为候选预处理工具继续观察，但还不建议直接作为最终底座。"
            else:
                preliminary = "当前项目更适合作为辅助摘要/预处理工具，暂时不适合作为主术语库候选方案。"

            st.markdown("#### 初步结论草稿")
            st.info(
                "\n".join(
                    [
                        preliminary,
                        f"术语正确性均分：{entity_avg}",
                        f"关系正确性均分：{relation_avg}",
                        f"入库价值均分：{helpfulness_avg}",
                        f"建议保留文档数：{keep_count}/{len(scored_rows)}",
                    ]
                )
            )

        st.markdown("---")
        with st.expander("低优先级信息：原始导入结果与清单明细"):
            if not result_rows:
                st.info("当前还没有导入结果。先抓取文档，再批量导入。")
            else:
                for row in result_rows:
                    st.markdown(
                        f"""
                        <div style="border-left:4px solid #38bdf8; padding:14px 16px; margin:10px 0;
                        background: rgba(255,255,255,0.03); border-radius: 0 12px 12px 0;">
                            <div style="font-weight:700; color:#f8fafc;">{row["doc_id"]} · {row["title"]}</div>
                            <div style="margin-top:8px; color:#cbd5e1;">状态：{row["status"]} | memory_id：{row["memory_id"]}</div>
                            <div style="margin-top:8px; color:#94a3b8; line-height:1.6;">{row["summary"]}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
            st.caption("这部分是辅助信息，信息密度较低，所以放在最后。")


if __name__ == "__main__":
    main()
