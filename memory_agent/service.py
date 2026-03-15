from __future__ import annotations

import base64
import csv
import hashlib
import json
import logging
import os
from io import StringIO
from pathlib import Path
from typing import Any, Optional, Union

from openai import OpenAI
from pypdf import PdfReader

from memory_agent.config import settings
from memory_agent.db import MemoryDB
from memory_agent.models import ConsolidationCreate, MemoryCreate

log = logging.getLogger("memory-agent")

TEXT_EXTENSIONS = {".txt", ".md", ".json", ".csv", ".log", ".xml", ".yaml", ".yml"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
PDF_EXTENSIONS = {".pdf"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | IMAGE_EXTENSIONS | PDF_EXTENSIONS


class LLMClient:
    def __init__(self) -> None:
        if not settings.api_key:
            raise RuntimeError("MEMORY_API_KEY is required")
        self.client = OpenAI(api_key=settings.api_key, base_url=settings.base_url)

    def structured_extract(self, source: str, raw_text: str) -> dict[str, Any]:
        prompt = (
            "你是一个记忆摄取代理。请根据输入内容输出严格 JSON，字段必须包含："
            "summary, entities, topics, importance。"
            "要求：summary 1-3 句；entities 为字符串数组；topics 为 2-6 个标签；"
            "importance 为 0 到 1 的浮点数。不要输出 JSON 之外的内容。"
        )
        response = self.client.chat.completions.create(
            model=settings.model_name,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": prompt},
                {
                    "role": "user",
                    "content": f"source: {source}\n\ncontent:\n{raw_text[:settings.max_text_chars]}",
                },
            ],
        )
        payload = json.loads(response.choices[0].message.content or "{}")
        return self._normalize_extract_payload(payload)

    def describe_image(self, source: str, image_bytes: bytes, mime_type: str) -> dict[str, Any]:
        encoded = base64.b64encode(image_bytes).decode("utf-8")
        prompt = (
            "你是一个视觉记忆摄取代理。请理解图片中的主体、文字、场景和关键信息，"
            "并输出严格 JSON，字段必须包含：raw_text, summary, entities, topics, importance。"
            "raw_text 需要详细描述图像内容，便于后续作为长期记忆。"
        )
        response = self.client.chat.completions.create(
            model=settings.vision_model_name,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": prompt},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": f"source: {source}"},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime_type};base64,{encoded}"},
                        },
                    ],
                },
            ],
        )
        payload = json.loads(response.choices[0].message.content or "{}")
        normalized = self._normalize_extract_payload(payload)
        normalized["raw_text"] = payload.get("raw_text") or normalized["summary"]
        return normalized

    def consolidate(self, memories: list[dict[str, Any]]) -> dict[str, Any]:
        prompt = (
            "你是一个记忆 consolidation 代理。你会从多条记忆中找出跨条目的模式。"
            "请输出严格 JSON，字段必须包含：summary, insight, connections。"
            "connections 是数组，每项包含 from_id, to_id, relationship。"
            "不要输出 JSON 之外的内容。"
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
        connections = payload.get("connections") or []
        valid_connections = []
        memory_ids = {item["id"] for item in memories}
        for item in connections:
            if item.get("from_id") in memory_ids and item.get("to_id") in memory_ids:
                valid_connections.append(
                    {
                        "from_id": int(item["from_id"]),
                        "to_id": int(item["to_id"]),
                        "relationship": str(item.get("relationship", ""))[:240],
                    }
                )
        return {
            "summary": str(payload.get("summary", "")).strip() or "No summary generated.",
            "insight": str(payload.get("insight", "")).strip() or "No insight generated.",
            "connections": valid_connections,
        }

    def answer(self, question: str, memories: list[dict[str, Any]], consolidations: list[dict[str, Any]]) -> str:
        prompt = (
            "你是一个记忆查询代理。只能基于提供的 memories 与 consolidations 回答。"
            "回答时优先给出结论，再引用 [Memory X]。如果信息不足，要明确说不知道。"
            "如果 memories 非空，禁止说“没有记忆”或引用 [Memory 0]。"
        )
        response = self.client.chat.completions.create(
            model=settings.model_name,
            messages=[
                {"role": "system", "content": prompt},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "question": question,
                            "memory_count": len(memories),
                            "memories": memories,
                            "consolidations": consolidations,
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        )
        return (response.choices[0].message.content or "").strip()

    def _normalize_extract_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        entities = [str(item).strip() for item in payload.get("entities", []) if str(item).strip()]
        topics = [str(item).strip() for item in payload.get("topics", []) if str(item).strip()]
        importance_raw = payload.get("importance", 0.5)
        try:
            importance = float(importance_raw)
        except (TypeError, ValueError):
            importance = 0.5
        importance = max(0.0, min(1.0, importance))
        return {
            "summary": str(payload.get("summary", "")).strip() or "No summary generated.",
            "entities": entities[:12],
            "topics": topics[:8],
            "importance": importance,
        }


class MemoryService:
    def __init__(self, db: Optional[MemoryDB] = None, llm: Optional[LLMClient] = None):
        self.db = db or MemoryDB()
        self.llm = llm or LLMClient()

    def ingest_text(self, text: str, source: str = "") -> dict[str, Any]:
        raw_text = text.strip()
        if not raw_text:
            raise ValueError("text is empty")
        content_hash = self._hash_text(raw_text)
        existing = self.db.memory_exists_by_hash(content_hash)
        if existing:
            return {"status": "duplicate", "memory": existing.model_dump(mode="json")}
        extracted = self.llm.structured_extract(source=source or "text", raw_text=raw_text)
        memory = self.db.create_memory(
            MemoryCreate(
                source=source,
                raw_text=raw_text[: settings.max_text_chars],
                summary=extracted["summary"],
                entities=extracted["entities"],
                topics=extracted["topics"],
                importance=extracted["importance"],
                content_hash=content_hash,
            )
        )
        return {"status": "stored", "memory": memory.model_dump(mode="json")}

    def ingest_file(self, file_path: Union[str, Path]) -> dict[str, Any]:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(str(path))
        suffix = path.suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            raise ValueError(f"unsupported file type: {suffix}")

        file_bytes = path.read_bytes()
        file_hash = hashlib.sha256(file_bytes).hexdigest()

        if suffix in TEXT_EXTENSIONS:
            raw_text = self._read_text_file(path)
            content_hash = self._hash_text(raw_text)
            if self.db.is_file_processed(path, file_hash):
                existing = self.db.memory_exists_by_hash(content_hash)
                return {
                    "status": "duplicate",
                    "memory": existing.model_dump(mode="json") if existing else None,
                }
            result = self.ingest_text(raw_text, source=path.name)
        elif suffix in PDF_EXTENSIONS:
            raw_text = self._read_pdf(path)
            content_hash = self._hash_text(raw_text)
            if self.db.is_file_processed(path, file_hash):
                existing = self.db.memory_exists_by_hash(content_hash)
                return {
                    "status": "duplicate",
                    "memory": existing.model_dump(mode="json") if existing else None,
                }
            result = self.ingest_text(raw_text, source=path.name)
        else:
            content_hash = file_hash
            if self.db.is_file_processed(path, file_hash):
                existing = self.db.memory_exists_by_hash(content_hash)
                return {
                    "status": "duplicate",
                    "memory": existing.model_dump(mode="json") if existing else None,
                }
            mime_type = self._mime_type(path)
            extracted = self.llm.describe_image(path.name, file_bytes, mime_type)
            existing = self.db.memory_exists_by_hash(content_hash)
            if existing:
                result = {"status": "duplicate", "memory": existing.model_dump(mode="json")}
            else:
                memory = self.db.create_memory(
                    MemoryCreate(
                        source=path.name,
                        raw_text=extracted["raw_text"][: settings.max_text_chars],
                        summary=extracted["summary"],
                        entities=extracted["entities"],
                        topics=extracted["topics"],
                        importance=extracted["importance"],
                        content_hash=content_hash,
                    )
                )
                result = {"status": "stored", "memory": memory.model_dump(mode="json")}

        self.db.mark_file_processed(path, file_hash)
        return result

    def consolidate(self) -> dict[str, Any]:
        memories = self.db.list_unconsolidated()
        if len(memories) < 2:
            return {"status": "skipped", "reason": "not enough unconsolidated memories"}
        input_payload = [
            {
                "id": item.id,
                "source": item.source,
                "summary": item.summary,
                "entities": item.entities,
                "topics": item.topics,
                "importance": item.importance,
                "created_at": item.created_at.isoformat(),
            }
            for item in memories
        ]
        result = self.llm.consolidate(input_payload)
        record = self.db.create_consolidation(
            ConsolidationCreate(
                source_ids=[item.id for item in memories],
                summary=result["summary"],
                insight=result["insight"],
                connections=result["connections"],
            )
        )
        return {"status": "consolidated", "consolidation": record.model_dump(mode="json")}

    def query(self, question: str) -> dict[str, Any]:
        if not question.strip():
            raise ValueError("question is empty")
        memories = [
            {
                "id": item.id,
                "source": item.source,
                "summary": item.summary,
                "entities": item.entities,
                "topics": item.topics,
                "connections": item.connections,
                "importance": item.importance,
                "created_at": item.created_at.isoformat(),
            }
            for item in self.db.list_memories(limit=settings.max_query_memories)
        ]
        consolidations = [item.model_dump(mode="json") for item in self.db.list_consolidations()]
        if not memories:
            return {"answer": "当前还没有任何记忆。先通过 Ingest 或 inbox 摄取一些内容。"}
        answer = self.llm.answer(question, memories, consolidations)
        if self._needs_query_fallback(answer, memories):
            answer = self._build_query_fallback(question, memories, consolidations)
        return {"answer": answer}

    def list_memories(self) -> list[dict[str, Any]]:
        return [item.model_dump(mode="json") for item in self.db.list_memories()]

    def status(self) -> dict[str, Any]:
        return self.db.status().model_dump()

    def delete_memory(self, memory_id: int) -> dict[str, Any]:
        deleted = self.db.delete_memory(memory_id)
        return {"status": "deleted" if deleted else "not_found", "memory_id": memory_id}

    def clear(self) -> dict[str, Any]:
        result = self.db.clear()
        inbox = settings.inbox_dir
        if inbox.exists():
            for item in inbox.iterdir():
                if item.name.startswith("."):
                    continue
                if item.is_file():
                    os.remove(item)
        return result

    def _hash_text(self, text: str) -> str:
        normalized = " ".join(text.split())
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    def _read_text_file(self, path: Path) -> str:
        suffix = path.suffix.lower()
        content = path.read_text(encoding="utf-8", errors="replace")
        if suffix == ".csv":
            rows = list(csv.reader(StringIO(content)))
            return "\n".join([", ".join(row) for row in rows[:200]])
        if suffix == ".json":
            try:
                return json.dumps(json.loads(content), ensure_ascii=False, indent=2)[: settings.max_text_chars]
            except json.JSONDecodeError:
                return content[: settings.max_text_chars]
        return content[: settings.max_text_chars]

    def _read_pdf(self, path: Path) -> str:
        reader = PdfReader(str(path))
        texts = []
        for page in reader.pages[:50]:
            texts.append(page.extract_text() or "")
        return "\n".join(texts)[: settings.max_text_chars]

    def _mime_type(self, path: Path) -> str:
        suffix = path.suffix.lower()
        mapping = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".gif": "image/gif",
            ".webp": "image/webp",
            ".bmp": "image/bmp",
        }
        return mapping.get(suffix, "application/octet-stream")

    def _needs_query_fallback(self, answer: str, memories: list[dict[str, Any]]) -> bool:
        if not memories:
            return False
        normalized = answer.lower()
        suspicious_markers = [
            "[memory 0]",
            "没有记住任何内容",
            "没有任何记忆",
            "memories 列表为空",
            "列表为空",
            "no memories",
        ]
        return any(marker in normalized for marker in suspicious_markers)

    def _build_query_fallback(
        self,
        question: str,
        memories: list[dict[str, Any]],
        consolidations: list[dict[str, Any]],
    ) -> str:
        top_memories = memories[:5]
        lines = [f"关于“{question}”，基于当前记忆可以确认这些重点：", ""]
        for memory in top_memories:
            lines.append(f"- {memory['summary']} [Memory {memory['id']}]")
        if consolidations:
            lines.append("")
            lines.append("最近的 consolidation insight：")
            for item in consolidations[:3]:
                source_ids = ", ".join(str(source_id) for source_id in item.get("source_ids", []))
                lines.append(f"- {item['insight']} [Consolidation from Memories {source_ids}]")
        lines.append("")
        lines.append("这是降级回答，因为模型返回了与现有记忆不一致的结果，系统已改为直接基于存储内容生成摘要。")
        return "\n".join(lines)
