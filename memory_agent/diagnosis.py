from __future__ import annotations

import hashlib
import json
import re
from typing import Any

import requests
from openai import OpenAI

from memory_agent.config import settings
from memory_agent.db import MemoryDB
from memory_agent.models import (
    ConsolidateRequest,
    DiagnosisRequest,
    HistoricalCaseImportRequest,
    HistoricalCaseMemoryCreate,
    HistoricalIngestRequest,
    PatternConsolidationCreate,
)

GENERIC_STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "that",
    "this",
    "have",
    "when",
    "service",
    "system",
    "current",
    "issue",
    "故障",
    "问题",
    "当前",
    "出现",
    "一个",
    "服务",
    "系统",
}

SAMPLE_CASES: list[dict[str, Any]] = [
    {
        "title": "配置变更导致健康检查失败",
        "source": "sample",
        "raw_text": "发布后部分新版本实例健康检查失败，5xx 激增，问题集中在新版本 Pod，控制面无明显异常。",
        "summary": "发布配置变更后，部分新实例健康检查失败并引发 5xx 激增。",
        "pattern_hint": "配置变更类故障",
        "products": ["ACK", "SLB", "Ingress"],
        "resource_types": ["cluster", "service", "load balancer"],
        "symptoms": ["5xx 激增", "健康检查失败", "新版本实例异常"],
        "error_codes": [],
        "impact_scope": "单集群部分服务不可用",
        "trigger_conditions": ["发布后短时间内出现异常", "Ingress 或 Service 配置变更"],
        "evidence": ["异常集中于新版本实例", "旧版本实例相对正常", "控制面无明显异常"],
        "preconditions": ["近期发生配置发布"],
        "root_cause": "配置变更导致探针路径、端口或后端注册不匹配，负载均衡健康检查失败。",
        "verification_steps": ["比对发布前后配置", "检查探针路径和端口", "核查后端注册状态"],
        "fix_actions": ["回滚错误配置", "修正探针和服务映射", "重新注册后端实例"],
    },
    {
        "title": "灰度发布后 targetPort 漂移导致新 Pod 持续失活",
        "source": "sample",
        "raw_text": "灰度发布后，新版本 Pod readinessProbe 连续失败，SLB 仅剔除新版本后端，旧版本访问基本正常。",
        "summary": "灰度发布引入端口映射漂移，新版本实例持续无法通过健康检查。",
        "pattern_hint": "配置变更类故障",
        "products": ["ACK", "SLB", "Service"],
        "resource_types": ["cluster", "service", "load balancer"],
        "symptoms": ["新版本实例异常", "健康检查失败", "部分 5xx"],
        "error_codes": [],
        "impact_scope": "灰度流量不可用，新版本实例被持续摘除",
        "trigger_conditions": ["灰度发布后出现异常", "Service targetPort 变更"],
        "evidence": ["异常集中于新版本实例", "旧版本实例基本正常", "服务映射发生调整"],
        "preconditions": ["近期发生灰度发布", "存在端口或探针配置改动"],
        "root_cause": "新版本 Service 或探针配置与容器实际监听端口不一致，导致新 Pod 无法通过健康检查。",
        "verification_steps": ["检查 Service targetPort", "检查容器监听端口", "对比新旧版本探针配置"],
        "fix_actions": ["修正 targetPort", "回滚灰度配置", "重新发布修正后的服务配置"],
    },
    {
        "title": "连接池耗尽导致数据库访问超时",
        "source": "sample",
        "raw_text": "数据库连接数接近上限，应用出现大量 timeout 和线程堆积，请求响应时间飙升。",
        "summary": "应用连接数逼近上限，请求堆积并出现大量超时。",
        "pattern_hint": "容量瓶颈类故障",
        "products": ["RDS", "应用服务"],
        "resource_types": ["database", "application"],
        "symptoms": ["请求超时", "数据库连接数高", "响应时间飙升"],
        "error_codes": ["Too many connections"],
        "impact_scope": "应用整体变慢，部分请求失败",
        "trigger_conditions": ["流量突增", "连接未及时释放"],
        "evidence": ["数据库连接数接近上限", "应用线程堆积"],
        "preconditions": ["连接池配置偏小或存在连接泄漏"],
        "root_cause": "数据库连接池耗尽或连接泄漏，导致请求等待和超时。",
        "verification_steps": ["检查连接池使用率", "查看慢 SQL 和连接释放情况", "核查流量变化"],
        "fix_actions": ["扩容连接池", "修复连接泄漏", "优化慢 SQL"],
    },
    {
        "title": "Redis 连接池耗尽引发请求级联超时",
        "source": "sample",
        "raw_text": "缓存连接池被打满，应用线程等待 Redis 连接，接口 RT 抖高并出现大量超时。",
        "summary": "缓存连接池耗尽导致应用线程阻塞，请求出现级联超时。",
        "pattern_hint": "容量瓶颈类故障",
        "products": ["Redis", "应用服务"],
        "resource_types": ["cache", "application"],
        "symptoms": ["请求超时", "RT 飙升", "线程堆积"],
        "error_codes": ["Timeout"],
        "impact_scope": "高并发接口大面积超时",
        "trigger_conditions": ["流量突增", "连接复用失效"],
        "evidence": ["Redis 连接池占满", "应用线程阻塞", "缓存命中率下降"],
        "preconditions": ["连接池上限偏小", "热点 Key 突发访问"],
        "root_cause": "Redis 连接池容量不足或连接未释放，导致应用线程等待缓存连接并触发级联超时。",
        "verification_steps": ["检查 Redis 连接池使用率", "核查热点 Key 访问量", "检查连接释放与超时设置"],
        "fix_actions": ["扩容连接池", "优化热点访问", "修复连接泄漏或超时配置"],
    },
    {
        "title": "RAM 策略收紧导致服务批量 AccessDenied",
        "source": "sample",
        "raw_text": "权限策略变更后，服务调用云资源接口批量报 AccessDenied，部分下游能力完全不可用。",
        "summary": "权限策略调整导致资源访问被拒绝，业务请求大面积失败。",
        "pattern_hint": "权限配置类故障",
        "products": ["RAM", "STS", "应用服务"],
        "resource_types": ["iam", "auth", "application"],
        "symptoms": ["鉴权失败", "请求拒绝", "能力不可用"],
        "error_codes": ["AccessDenied"],
        "impact_scope": "部分依赖云资源的服务不可用",
        "trigger_conditions": ["权限策略调整", "角色授权范围缩小"],
        "evidence": ["统一报 AccessDenied", "变更后立即出现异常"],
        "preconditions": ["近期存在权限配置发布"],
        "root_cause": "RAM 角色或策略收紧后未覆盖服务运行所需权限，导致调用云资源接口被拒绝。",
        "verification_steps": ["核查角色策略", "比对变更前后权限", "验证 STS 临时凭证作用域"],
        "fix_actions": ["回滚权限策略", "补齐缺失权限", "重新生成并验证凭证"],
    },
    {
        "title": "STS 角色链路变更导致临时凭证失效",
        "source": "sample",
        "raw_text": "角色切换链路调整后，服务端获取到的临时凭证无法访问目标资源，调用持续返回 AccessDenied。",
        "summary": "角色链路调整导致 STS 临时凭证作用域不正确，触发持续鉴权失败。",
        "pattern_hint": "权限配置类故障",
        "products": ["STS", "RAM", "应用服务"],
        "resource_types": ["auth", "iam", "application"],
        "symptoms": ["AccessDenied", "鉴权失败", "调用被拒绝"],
        "error_codes": ["AccessDenied"],
        "impact_scope": "依赖临时凭证的调用链大面积失败",
        "trigger_conditions": ["角色链路调整", "信任策略变更"],
        "evidence": ["STS 凭证可获取但访问失败", "资源访问统一被拒绝"],
        "preconditions": ["近期发生角色信任关系调整"],
        "root_cause": "STS AssumeRole 链路或信任策略变更后，生成的临时凭证未具备目标资源访问权限。",
        "verification_steps": ["检查 AssumeRole 链路", "核查角色信任策略", "验证临时凭证的权限边界"],
        "fix_actions": ["恢复角色链路", "修正信任策略", "重新申请并验证凭证"],
    },
    {
        "title": "VPC 路由漂移导致跨可用区调用间歇失败",
        "source": "sample",
        "raw_text": "网络变更后，跨可用区访问出现间歇性超时，部分实例可以访问，部分实例持续失败。",
        "summary": "路由漂移造成部分链路不可达，跨可用区调用出现间歇性超时。",
        "pattern_hint": "网络路由类故障",
        "products": ["VPC", "SLB", "ECS"],
        "resource_types": ["network", "route", "compute"],
        "symptoms": ["连接超时", "部分实例不可达", "跨 AZ 调用失败"],
        "error_codes": [],
        "impact_scope": "部分链路不可用，访问成功率显著下降",
        "trigger_conditions": ["网络配置变更", "路由表调整"],
        "evidence": ["同集群内表现不一致", "部分实例持续超时", "变更后立即出现异常"],
        "preconditions": ["近期发生网络调整"],
        "root_cause": "VPC 路由表或相关网络转发表漂移，导致部分跨可用区链路不可达。",
        "verification_steps": ["核查路由表变更", "对比异常与正常实例网络路径", "检查跨 AZ 转发表"],
        "fix_actions": ["回滚路由变更", "修正异常路由项", "重新验证跨 AZ 连通性"],
    },
    {
        "title": "NAT 网关 SNAT 规则异常导致外呼链路失败",
        "source": "sample",
        "raw_text": "出网策略调整后，部分实例无法访问外部依赖，连接在建立阶段超时，业务请求失败率升高。",
        "summary": "SNAT 规则异常导致部分实例无法正常出网，外呼链路出现大面积失败。",
        "pattern_hint": "网络路由类故障",
        "products": ["VPC", "NAT", "ECS"],
        "resource_types": ["network", "nat", "compute"],
        "symptoms": ["外呼失败", "连接超时", "下游调用异常"],
        "error_codes": [],
        "impact_scope": "依赖外部服务的调用链路持续失败",
        "trigger_conditions": ["SNAT 策略变更", "出网规则调整"],
        "evidence": ["部分实例无法访问外网", "依赖调用建立连接超时"],
        "preconditions": ["近期发生出网配置调整"],
        "root_cause": "NAT 网关 SNAT 配置异常或未正确绑定，导致部分实例出网流量无法转发。",
        "verification_steps": ["核查 SNAT 规则", "验证实例出网 IP", "检查相关路由与绑定关系"],
        "fix_actions": ["修正 SNAT 规则", "恢复正确绑定", "验证外呼链路恢复情况"],
    },
    {
        "title": "ECS 系统盘写满导致应用频繁重启",
        "source": "sample",
        "raw_text": "应用日志持续增长导致系统盘空间耗尽，服务容器频繁重启并出现大量 5xx。",
        "summary": "磁盘空间耗尽触发服务重启，业务请求出现大量失败。",
        "pattern_hint": "主机资源类故障",
        "products": ["ECS", "应用服务"],
        "resource_types": ["compute", "disk", "application"],
        "symptoms": ["频繁重启", "5xx 激增", "写入失败"],
        "error_codes": ["No space left on device"],
        "impact_scope": "单机或单批实例不可用",
        "trigger_conditions": ["日志暴涨", "磁盘清理策略失效"],
        "evidence": ["磁盘使用率 100%", "应用重启频繁", "日志写入失败"],
        "preconditions": ["日志目录持续增长"],
        "root_cause": "系统盘被日志或临时文件写满，导致应用写入失败并频繁重启。",
        "verification_steps": ["检查磁盘使用率", "核查日志目录占用", "确认重启与磁盘告警时间关系"],
        "fix_actions": ["清理磁盘空间", "限制日志滚动大小", "扩容磁盘或迁移日志目录"],
    },
    {
        "title": "节点 inode 耗尽导致 Pod 无法正常启动",
        "source": "sample",
        "raw_text": "节点磁盘剩余空间尚可，但 inode 使用率打满，Pod 启动时无法创建文件并持续失败。",
        "summary": "inode 资源耗尽导致文件创建失败，Pod 启动与服务发布受到影响。",
        "pattern_hint": "主机资源类故障",
        "products": ["ECS", "ACK"],
        "resource_types": ["compute", "filesystem", "cluster"],
        "symptoms": ["Pod 启动失败", "文件创建失败", "发布阻塞"],
        "error_codes": ["No space left on device"],
        "impact_scope": "节点上 Pod 调度和启动异常",
        "trigger_conditions": ["小文件暴涨", "临时目录未清理"],
        "evidence": ["inode 使用率 100%", "磁盘空间仍有余量", "创建文件报错"],
        "preconditions": ["节点存在大量小文件"],
        "root_cause": "节点 inode 耗尽，导致文件系统无法继续创建文件，Pod 无法正常启动。",
        "verification_steps": ["检查 inode 使用率", "定位小文件目录", "对比磁盘空间与 inode 指标"],
        "fix_actions": ["清理小文件", "优化临时文件清理策略", "必要时扩容或迁移节点"],
    },
]


class DiagnosisLLMClient:
    def __init__(self) -> None:
        if not settings.api_key:
            raise RuntimeError("DIAGNOSIS_API_KEY is required when LLM is enabled")
        self.client = OpenAI(api_key=settings.api_key, base_url=settings.base_url)

    def extract_memory(self, payload: HistoricalIngestRequest) -> dict[str, Any]:
        prompt = (
            "你是历史故障案例摄取代理。请将输入案例文本抽取成严格 JSON，字段必须包含："
            "title, summary, pattern_hint, products, resource_types, symptoms, error_codes, impact_scope, "
            "trigger_conditions, evidence, preconditions, root_cause, verification_steps, fix_actions。"
            "不要输出 JSON 之外的内容。"
        )
        response = self.client.chat.completions.create(
            model=settings.model_name,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": prompt},
                {
                    "role": "user",
                    "content": f"title: {payload.title}\nsource: {payload.source}\n\ntext:\n{payload.raw_text[:12000]}",
                },
            ],
        )
        extracted = json.loads(response.choices[0].message.content or "{}")
        extracted["title"] = str(extracted.get("title") or payload.title or "未命名案例").strip()
        extracted["source"] = payload.source
        extracted["raw_text"] = payload.raw_text
        return self._normalize_memory_payload(extracted)

    def consolidate(self, memories: list[dict[str, Any]]) -> dict[str, Any]:
        prompt = (
            "你是故障模式 consolidation 代理。你会从多条历史故障案例中找出共同模式。"
            "请输出严格 JSON，字段包含：title, pattern, summary, insight, signals。不要输出 JSON 之外内容。"
        )
        response = self.client.chat.completions.create(
            model=settings.model_name,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(memories, ensure_ascii=False)},
            ],
        )
        payload = json.loads(response.choices[0].message.content or "{}")
        return {
            "title": str(payload.get("title", "")).strip() or "历史故障模式",
            "pattern": str(payload.get("pattern", "")).strip(),
            "summary": str(payload.get("summary", "")).strip() or "未生成摘要",
            "insight": str(payload.get("insight", "")).strip() or "未生成洞察",
            "signals": self._listify(payload.get("signals")),
        }

    def refine_diagnosis(self, question: str, snapshot: dict[str, Any], memories: list[dict[str, Any]], patterns: list[dict[str, Any]], base_result: dict[str, Any]) -> dict[str, Any]:
        prompt = (
            "你是故障诊断代理。只能基于 incident_snapshot、相关历史案例 memories、pattern consolidations 和本地诊断结果回答。"
            "输出严格 JSON，字段包含：summary, top_hypotheses。top_hypotheses 每项包含 rank, hypothesis, confidence, supporting_evidence, missing_evidence, recommended_checks。"
        )
        response = self.client.chat.completions.create(
            model=settings.model_name,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": prompt},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "question": question,
                            "incident_snapshot": snapshot,
                            "retrieved_memories": memories,
                            "retrieved_patterns": patterns,
                            "base_result": base_result,
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        )
        payload = json.loads(response.choices[0].message.content or "{}")
        return {
            "summary": str(payload.get("summary") or base_result["summary"]).strip(),
            "top_hypotheses": payload.get("top_hypotheses") or base_result["top_hypotheses"],
        }

    def _normalize_memory_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "title": str(payload.get("title", "")).strip(),
            "source": str(payload.get("source", "manual")).strip() or "manual",
            "raw_text": str(payload.get("raw_text", "")).strip(),
            "summary": str(payload.get("summary", "")).strip(),
            "pattern_hint": str(payload.get("pattern_hint", "")).strip(),
            "products": self._listify(payload.get("products")),
            "resource_types": self._listify(payload.get("resource_types")),
            "symptoms": self._listify(payload.get("symptoms")),
            "error_codes": self._listify(payload.get("error_codes")),
            "impact_scope": str(payload.get("impact_scope", "")).strip(),
            "trigger_conditions": self._listify(payload.get("trigger_conditions")),
            "evidence": self._listify(payload.get("evidence")),
            "preconditions": self._listify(payload.get("preconditions")),
            "root_cause": str(payload.get("root_cause", "")).strip(),
            "verification_steps": self._listify(payload.get("verification_steps")),
            "fix_actions": self._listify(payload.get("fix_actions")),
        }

    def _listify(self, value: Any) -> list[str]:
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str):
            return [part.strip() for part in re.split(r"[\n,;；，]+", value) if part.strip()]
        return []


class RAGAdapter:
    def __init__(self) -> None:
        self.http = requests.Session()
        self.http.trust_env = False

    def retrieve(self, question: str, snapshot: dict[str, Any], memories: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if settings.rag_endpoint:
            try:
                response = self.http.post(
                    settings.rag_endpoint,
                    json={"question": question, "incident_snapshot": snapshot},
                    timeout=15,
                )
                response.raise_for_status()
                payload = response.json()
                items = payload.get("items") or payload.get("results") or []
                return [item for item in items if isinstance(item, dict)]
            except Exception:
                pass
        return self._local_retrieve(snapshot, memories)

    def _local_retrieve(self, snapshot: dict[str, Any], memories: list[dict[str, Any]]) -> list[dict[str, Any]]:
        query_terms = set(snapshot.get("derived_terms", []))
        results = []
        for memory in memories:
            chunks = self._chunk_memory(memory)
            for text in chunks:
                chunk_terms = self._tokenize(text)
                overlap = query_terms & chunk_terms
                if not overlap:
                    continue
                results.append(
                    {
                        "memory_id": memory["id"],
                        "memory_title": memory["title"],
                        "chunk_text": text,
                        "score": len(overlap) / max(1, len(chunk_terms)),
                    }
                )
        results.sort(key=lambda item: item["score"], reverse=True)
        return results[:8]

    def _chunk_memory(self, memory: dict[str, Any]) -> list[str]:
        texts = [
            memory.get("summary", ""),
            memory.get("root_cause", ""),
            *memory.get("symptoms", []),
            *memory.get("trigger_conditions", []),
            *memory.get("evidence", []),
            *memory.get("verification_steps", []),
        ]
        if memory.get("raw_text"):
            texts.extend([line.strip() for line in memory["raw_text"].splitlines()[:20] if line.strip()])
        return [text for text in texts if text]

    def _tokenize(self, text: str) -> set[str]:
        tokens: set[str] = set()
        for word in re.findall(r"[A-Za-z0-9._/-]{2,}", text.lower()):
            if word not in GENERIC_STOPWORDS:
                tokens.add(word)
        for block in re.findall(r"[\u4e00-\u9fff]{2,}", text):
            if len(block) <= 4:
                tokens.add(block)
                continue
            for size in (2, 3, 4):
                for index in range(0, len(block) - size + 1):
                    tokens.add(block[index : index + size])
        return tokens


class HistoricalDiagnosisService:
    def __init__(self, db: MemoryDB | None = None):
        self.db = db or MemoryDB()
        self.rag = RAGAdapter()
        self._llm = None

    def seed_sample_cases(self) -> dict[str, Any]:
        inserted = 0
        duplicates = 0
        for item in SAMPLE_CASES:
            payload = HistoricalCaseMemoryCreate(**item, signature=self._signature(item))
            existing = self.db.memory_exists_by_signature(payload.signature)
            if existing:
                duplicates += 1
                continue
            self.db.create_memory(payload)
            inserted += 1
        return {
            "status": "seeded",
            "inserted": inserted,
            "duplicates": duplicates,
            "total_memories": len(self.db.list_memories()),
        }

    def ingest_case(self, payload: HistoricalIngestRequest) -> dict[str, Any]:
        raw_text = payload.raw_text.strip()
        if not raw_text:
            raise ValueError("raw_text is required")
        memory_payload = self._extract_or_heuristic(payload)
        signature = self._signature(memory_payload)
        existing = self.db.memory_exists_by_signature(signature)
        if existing:
            return {"status": "duplicate", "memory": existing.model_dump(mode="json")}
        record = self.db.create_memory(HistoricalCaseMemoryCreate(**memory_payload, signature=signature))
        return {"status": "stored", "memory": record.model_dump(mode="json")}

    def import_structured_case(self, payload: HistoricalCaseImportRequest) -> dict[str, Any]:
        signature = payload.signature or self._signature(payload.model_dump())
        existing = self.db.memory_exists_by_signature(signature)
        if existing:
            return {"status": "duplicate", "memory": existing.model_dump(mode="json")}
        record = self.db.create_memory(payload.model_copy(update={"signature": signature}))
        return {"status": "stored", "memory": record.model_dump(mode="json")}

    def list_memories(self) -> list[dict[str, Any]]:
        return [item.model_dump(mode="json") for item in self.db.list_memories()]

    def list_patterns(self) -> list[dict[str, Any]]:
        return [item.model_dump(mode="json") for item in self.db.list_pattern_consolidations()]

    def list_runs(self) -> list[dict[str, Any]]:
        return [item.model_dump(mode="json") for item in self.db.list_diagnosis_runs()]

    def clear_all(self) -> dict[str, Any]:
        return self.db.clear_all()

    def consolidate(self, request: ConsolidateRequest | None = None) -> dict[str, Any]:
        request = request or ConsolidateRequest()
        memories = self.db.list_unconsolidated()
        if len(memories) < 2:
            return {"status": "skipped", "reason": "not enough unconsolidated memories"}
        grouped_payloads = self._group_memories_for_consolidation([item.model_dump(mode="json") for item in memories])
        if not grouped_payloads:
            return {"status": "skipped", "reason": "not enough related unconsolidated memories"}
        grouped_payloads = grouped_payloads[: max(1, request.max_groups)]

        records = []
        for payload in grouped_payloads:
            use_llm = bool(request.use_llm and settings.llm_enabled)
            if use_llm:
                try:
                    data = self._get_llm().consolidate(payload)
                except Exception:
                    data = self._heuristic_consolidate(payload)
            else:
                data = self._heuristic_consolidate(payload)
            record = self.db.create_pattern_consolidation(
                PatternConsolidationCreate(
                    title=data["title"],
                    pattern=data["pattern"],
                    summary=data["summary"],
                    insight=data["insight"],
                    source_ids=[item["id"] for item in payload],
                    signals=data["signals"],
                )
            )
            records.append(record.model_dump(mode="json"))

        return {
            "status": "consolidated",
            "created": len(records),
            "llm_used": bool(request.use_llm and settings.llm_enabled),
            "consolidation": records[0],
            "consolidations": records,
        }

    def diagnose(self, payload: DiagnosisRequest) -> dict[str, Any]:
        snapshot = self._normalize_snapshot(payload.question, payload.incident_snapshot)
        memories = [item.model_dump(mode="json") for item in self.db.list_memories(limit=300)]
        patterns = [item.model_dump(mode="json") for item in self.db.list_pattern_consolidations(limit=100)]
        if not memories:
            return {
                "summary": "当前没有历史故障记忆，请先通过 ingest 导入案例。",
                "top_hypotheses": [],
                "pattern_cluster": "",
                "diagnostic_gaps": ["缺少历史故障记忆"],
                "incident_snapshot": snapshot,
                "retrieved_memories": [],
                "retrieved_patterns": [],
                "rag_context": [],
                "llm_used": False,
                "rag_used": False,
            }

        rag_context = []
        rag_used = False
        rag_boosts: dict[int, float] = {}
        if payload.use_rag and settings.rag_enabled:
            rag_context = self.rag.retrieve(payload.question, snapshot, memories)
            rag_used = bool(rag_context)
            for item in rag_context:
                memory_id = int(item.get("memory_id") or 0)
                rag_boosts[memory_id] = max(rag_boosts.get(memory_id, 0.0), float(item.get("score", 0.0)) * 5)

        ranked_memories = []
        for memory in memories:
            item = self._score_memory(snapshot, memory)
            item["score"] += rag_boosts.get(memory["id"], 0.0)
            if item["score"] > 0:
                if memory["id"] in rag_boosts:
                    item["supporting_evidence"].append("RAG 检索命中该历史案例片段")
                ranked_memories.append(item)
        ranked_memories.sort(key=lambda x: x["score"], reverse=True)
        ranked_memories = [item for item in ranked_memories if item["score"] >= 4][: max(1, min(payload.top_k, 5))]

        retrieved_patterns = self._retrieve_patterns(snapshot, patterns, ranked_memories)
        result = self._build_diagnosis_result(snapshot, ranked_memories, retrieved_patterns, rag_context)
        llm_used = False
        if payload.use_llm and settings.llm_enabled and ranked_memories:
            try:
                refined = self._get_llm().refine_diagnosis(
                    payload.question,
                    snapshot,
                    [item["memory"] for item in ranked_memories],
                    retrieved_patterns,
                    result,
                )
                result["summary"] = refined["summary"]
                result["top_hypotheses"] = refined["top_hypotheses"]
                llm_used = True
            except Exception:
                llm_used = False

        result["llm_used"] = llm_used
        result["rag_used"] = rag_used
        run = self.db.create_diagnosis_run(snapshot.get("title") or payload.question, snapshot, result)
        result["run_id"] = run.id
        return result

    def _extract_or_heuristic(self, payload: HistoricalIngestRequest) -> dict[str, Any]:
        if payload.use_llm and settings.llm_enabled:
            return self._get_llm().extract_memory(payload)
        return self._heuristic_extract(payload)

    def _heuristic_extract(self, payload: HistoricalIngestRequest) -> dict[str, Any]:
        text = payload.raw_text
        products = self._extract_matches(text, ["ACK", "SLB", "Ingress", "RDS", "RAM", "STS", "VPC", "NAT", "ECS"])
        symptoms = self._extract_matches(text, ["5xx", "健康检查失败", "请求超时", "连接超时", "鉴权失败", "AccessDenied"])
        error_codes = self._extract_error_codes(text)
        pattern_hint = self._infer_pattern_hint(text, products, symptoms, error_codes)
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return {
            "title": payload.title.strip() or (lines[0][:40] if lines else "未命名案例"),
            "source": payload.source,
            "raw_text": text,
            "summary": lines[0][:120] if lines else text[:120],
            "pattern_hint": pattern_hint,
            "products": products,
            "resource_types": [],
            "symptoms": symptoms,
            "error_codes": error_codes,
            "impact_scope": "",
            "trigger_conditions": [],
            "evidence": [],
            "preconditions": [],
            "root_cause": "",
            "verification_steps": [],
            "fix_actions": [],
        }

    def _heuristic_consolidate(self, memories: list[dict[str, Any]]) -> dict[str, Any]:
        pattern_terms = []
        for memory in memories:
            pattern_terms.extend(memory.get("products", [])[:2])
            pattern_terms.extend(memory.get("symptoms", [])[:2])
        title = " / ".join(pattern_terms[:3]) if pattern_terms else "历史故障模式"
        return {
            "title": title,
            "pattern": memories[0].get("pattern_hint", ""),
            "summary": f"这批历史故障案例在产品、症状或触发条件上存在明显重合，可视为同一类经验模式。",
            "insight": "优先把相似案例作为诊断先验，并在当前故障中补齐关键验证证据。",
            "signals": pattern_terms[:6],
        }

    def _group_memories_for_consolidation(self, memories: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
        groups: dict[str, list[dict[str, Any]]] = {}
        singles: list[dict[str, Any]] = []
        for memory in memories:
            key = self._memory_group_key(memory)
            if key:
                groups.setdefault(key, []).append(memory)
            else:
                singles.append(memory)

        grouped = [items for items in groups.values() if len(items) >= 2]
        if singles:
            for index in range(0, len(singles), 2):
                batch = singles[index : index + 2]
                if len(batch) >= 2:
                    grouped.append(batch)
        return grouped

    def _memory_group_key(self, memory: dict[str, Any]) -> str:
        pattern_hint = str(memory.get("pattern_hint", "")).strip()
        if pattern_hint:
            return pattern_hint
        products = memory.get("products", [])
        if products:
            return f"products:{'/'.join(products[:2])}"
        symptoms = memory.get("symptoms", [])
        if symptoms:
            return f"symptoms:{'/'.join(symptoms[:2])}"
        return ""

    def _normalize_snapshot(self, question: str, snapshot: dict[str, Any]) -> dict[str, Any]:
        data = dict(snapshot or {})
        normalized = {
            "question": question.strip(),
            "title": str(data.get("title", "")).strip() or question.strip(),
            "products": self._listify(data.get("products")),
            "symptoms": self._listify(data.get("symptoms")),
            "error_codes": self._listify(data.get("error_codes")),
            "impact_scope": str(data.get("impact_scope", "")).strip(),
            "recent_changes": self._listify(data.get("recent_changes")),
            "evidence": self._listify(data.get("evidence")),
            "excluded_hypotheses": self._listify(data.get("excluded_hypotheses")),
            "extensions": data.get("extensions") or {},
        }
        text_blob = "\n".join(
            [
                normalized["question"],
                normalized["title"],
                normalized["impact_scope"],
                *normalized["products"],
                *normalized["symptoms"],
                *normalized["error_codes"],
                *normalized["recent_changes"],
                *normalized["evidence"],
            ]
        )
        if not normalized["error_codes"]:
            normalized["error_codes"] = self._extract_error_codes(text_blob)
        normalized["derived_terms"] = sorted(self._tokenize(text_blob))
        return normalized

    def _score_memory(self, snapshot: dict[str, Any], memory: dict[str, Any]) -> dict[str, Any]:
        products_overlap = self._overlap(snapshot["products"], memory["products"])
        symptoms_overlap = self._overlap(snapshot["symptoms"], memory["symptoms"])
        errors_overlap = self._overlap(snapshot["error_codes"], memory["error_codes"])
        change_overlap = self._overlap(snapshot["recent_changes"], memory["trigger_conditions"])
        evidence_overlap = self._overlap(snapshot["evidence"], memory["evidence"])
        token_overlap = self._token_overlap(snapshot["derived_terms"], self._tokenize_memory(memory))
        contradiction = self._overlap(snapshot["excluded_hypotheses"], [memory["root_cause"], memory["pattern_hint"]])
        score = (
            len(products_overlap) * 4
            + len(symptoms_overlap) * 3
            + len(errors_overlap) * 5
            + len(change_overlap) * 2
            + len(evidence_overlap) * 2
            + token_overlap * 4
            - len(contradiction) * 4
        )
        return {
            "memory": memory,
            "score": max(0.0, float(score)),
            "supporting_evidence": [
                *[f"产品重合：{item}" for item in products_overlap],
                *[f"症状重合：{item}" for item in symptoms_overlap],
                *[f"错误码命中：{item}" for item in errors_overlap],
                *[f"触发条件接近：{item}" for item in change_overlap],
                *[f"证据吻合：{item}" for item in evidence_overlap],
            ],
            "contradicting_evidence": [f"已排除项与该历史案例冲突：{item}" for item in contradiction],
            "missing_evidence": [
                item
                for item in memory["verification_steps"]
                if not self._matches_any(item, snapshot["evidence"] + snapshot["recent_changes"])
            ],
        }

    def _retrieve_patterns(self, snapshot: dict[str, Any], patterns: list[dict[str, Any]], ranked_memories: list[dict[str, Any]]) -> list[dict[str, Any]]:
        memory_ids = {item["memory"]["id"] for item in ranked_memories}
        query_terms = set(snapshot.get("derived_terms", []))
        scored = []
        for pattern in patterns:
            base = len(memory_ids & set(pattern.get("source_ids", []))) * 3
            signal_terms = self._tokenize(" ".join(pattern.get("signals", [])))
            overlap = query_terms & signal_terms
            score = base + len(overlap)
            if score > 0:
                scored.append((score, pattern))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [pattern for _, pattern in scored[:3]]

    def _build_diagnosis_result(self, snapshot: dict[str, Any], ranked_memories: list[dict[str, Any]], patterns: list[dict[str, Any]], rag_context: list[dict[str, Any]]) -> dict[str, Any]:
        if not ranked_memories:
            return {
                "summary": "没有找到足够相似的历史案例，当前更适合补充关键证据后再诊断。",
                "top_hypotheses": [],
                "pattern_cluster": patterns[0]["pattern"] if patterns else "",
                "diagnostic_gaps": ["缺少足够相似的历史案例", "需要补充更具体的症状、产品或错误码"],
                "incident_snapshot": snapshot,
                "retrieved_memories": [],
                "retrieved_patterns": patterns,
                "rag_context": rag_context[:5],
            }

        hypotheses = []
        gaps: list[str] = []
        for index, item in enumerate(ranked_memories, start=1):
            memory = item["memory"]
            for gap in item["missing_evidence"][:3]:
                if gap not in gaps:
                    gaps.append(gap)
            hypotheses.append(
                {
                    "rank": index,
                    "hypothesis": memory["root_cause"] or memory["summary"],
                    "confidence": round(min(0.95, 0.35 + item["score"] / 20), 2),
                    "supporting_evidence": item["supporting_evidence"][:5],
                    "contradicting_evidence": item["contradicting_evidence"][:3],
                    "missing_evidence": item["missing_evidence"][:3],
                    "recommended_checks": memory["verification_steps"][:4],
                    "similar_memories": [memory["title"]],
                    "match_score": round(item["score"], 2),
                }
            )
        top_memory = ranked_memories[0]["memory"]
        top_pattern = patterns[0]["pattern"] if patterns else top_memory.get("pattern_hint", "")
        return {
            "summary": f"当前故障与历史案例记忆“{top_memory['title']}”最为接近，建议优先按相关模式进行验证。",
            "top_hypotheses": hypotheses,
            "pattern_cluster": top_pattern,
            "diagnostic_gaps": gaps[:5],
            "incident_snapshot": snapshot,
            "retrieved_memories": [item["memory"] for item in ranked_memories],
            "retrieved_patterns": patterns,
            "rag_context": rag_context[:5],
        }

    def _get_llm(self) -> DiagnosisLLMClient:
        if self._llm is None:
            self._llm = DiagnosisLLMClient()
        return self._llm

    def _signature(self, payload: dict[str, Any]) -> str:
        normalized = json.dumps(
            {
                "title": payload.get("title", ""),
                "raw_text": payload.get("raw_text", ""),
                "root_cause": payload.get("root_cause", ""),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    def _extract_matches(self, text: str, candidates: list[str]) -> list[str]:
        return [item for item in candidates if item.lower() in text.lower()]

    def _extract_error_codes(self, text: str) -> list[str]:
        return sorted(
            {
                match.group(0)
                for match in re.finditer(r"\b[A-Z][A-Z0-9_-]{2,}\b", text)
                if len(match.group(0)) >= 4
            }
        )[:6]

    def _listify(self, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str):
            return [part.strip() for part in re.split(r"[\n,;；，]+", value) if part.strip()]
        return [str(value).strip()] if str(value).strip() else []

    def _infer_pattern_hint(
        self,
        text: str,
        products: list[str],
        symptoms: list[str],
        error_codes: list[str],
    ) -> str:
        lowered = text.lower()
        if any(token in lowered for token in ["配置变更", "发布后", "probe", "ingress", "targetport"]) or "健康检查失败" in symptoms:
            return "配置变更类故障"
        if any(token in lowered for token in ["accessdenied", "权限", "鉴权", "assumerole"]) or "AccessDenied" in error_codes:
            return "权限配置类故障"
        if any(token in lowered for token in ["连接池", "超时", "timeout", "rt"]) or "请求超时" in symptoms:
            return "容量瓶颈类故障"
        if any(token in lowered for token in ["路由", "snat", "出网", "跨可用区", "网络"]) or any(item in products for item in ["VPC", "NAT"]):
            return "网络路由类故障"
        if any(token in lowered for token in ["磁盘", "inode", "重启", "no space left"]) or "No space left on device" in error_codes:
            return "主机资源类故障"
        return ""

    def _tokenize_memory(self, memory: dict[str, Any]) -> set[str]:
        parts = [
            memory.get("title", ""),
            memory.get("summary", ""),
            memory.get("pattern_hint", ""),
            memory.get("impact_scope", ""),
            memory.get("root_cause", ""),
            *memory.get("products", []),
            *memory.get("resource_types", []),
            *memory.get("symptoms", []),
            *memory.get("error_codes", []),
            *memory.get("trigger_conditions", []),
            *memory.get("evidence", []),
        ]
        return self._tokenize("\n".join(parts))

    def _tokenize(self, text: str) -> set[str]:
        tokens: set[str] = set()
        for word in re.findall(r"[A-Za-z0-9._/-]{2,}", text.lower()):
            if word not in GENERIC_STOPWORDS:
                tokens.add(word)
        for block in re.findall(r"[\u4e00-\u9fff]{2,}", text):
            if len(block) <= 4:
                tokens.add(block)
                continue
            for size in (2, 3, 4):
                for index in range(0, len(block) - size + 1):
                    gram = block[index : index + size]
                    if gram not in GENERIC_STOPWORDS:
                        tokens.add(gram)
        return tokens

    def _overlap(self, left: list[str], right: list[str]) -> list[str]:
        hits = []
        for item in left:
            for candidate in right:
                if self._matches(item, candidate):
                    if candidate not in hits:
                        hits.append(candidate)
        return hits

    def _matches_any(self, text: str, candidates: list[str]) -> bool:
        return any(self._matches(text, candidate) for candidate in candidates)

    def _matches(self, left: str, right: str) -> bool:
        left_norm = left.strip().lower()
        right_norm = right.strip().lower()
        if not left_norm or not right_norm:
            return False
        if left_norm in right_norm or right_norm in left_norm:
            return True
        left_tokens = self._tokenize(left_norm)
        right_tokens = self._tokenize(right_norm)
        if not left_tokens or not right_tokens:
            return False
        threshold = max(1, min(len(left_tokens), len(right_tokens)) // 2)
        if len(left_tokens) > 1 and len(right_tokens) > 1:
            threshold = max(2, threshold)
        return len(left_tokens & right_tokens) >= threshold

    def _token_overlap(self, left_tokens: list[str], right_tokens: set[str]) -> float:
        if not left_tokens or not right_tokens:
            return 0.0
        overlap = set(left_tokens) & right_tokens
        return len(overlap) / max(1, min(len(left_tokens), len(right_tokens)))
