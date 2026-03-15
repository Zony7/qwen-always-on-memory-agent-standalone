import tempfile
import unittest
from pathlib import Path

from memory_agent.config import settings
from memory_agent.db import MemoryDB
from memory_agent.service import MemoryService


class FakeLLM:
    def structured_extract(self, source: str, raw_text: str):
        words = raw_text.split()
        return {
            "summary": f"Summary for {source or 'text'}",
            "entities": [words[0]] if words else [],
            "topics": ["test", "memory"],
            "importance": 0.75,
        }

    def describe_image(self, source: str, image_bytes: bytes, mime_type: str):
        return {
            "raw_text": f"Image description for {source}",
            "summary": f"Image summary for {source}",
            "entities": ["image"],
            "topics": ["vision", "test"],
            "importance": 0.6,
        }

    def consolidate(self, memories):
        return {
            "summary": "Combined summary",
            "insight": "Shared pattern discovered",
            "connections": [
                {
                    "from_id": memories[0]["id"],
                    "to_id": memories[1]["id"],
                    "relationship": "related topic",
                }
            ],
        }

    def answer(self, question: str, memories, consolidations):
        return f"Answer to: {question} using {len(memories)} memories and {len(consolidations)} consolidations"


class BadAnswerLLM(FakeLLM):
    def answer(self, question: str, memories, consolidations):
        return "你目前没有记住任何内容。[Memory 0]"


class MemoryServiceSmokeTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.inbox = self.root / "inbox"
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.db = MemoryDB(self.root / "memory.db")
        self.original_inbox = settings.inbox_dir
        settings.inbox_dir = self.inbox
        self.service = MemoryService(db=self.db, llm=FakeLLM())

    def tearDown(self):
        settings.inbox_dir = self.original_inbox
        self.temp_dir.cleanup()

    def test_ingest_text_and_duplicate_detection(self):
        first = self.service.ingest_text("alpha beta gamma", source="note-1")
        second = self.service.ingest_text("alpha   beta gamma", source="note-1")

        self.assertEqual(first["status"], "stored")
        self.assertEqual(second["status"], "duplicate")
        self.assertEqual(self.service.status()["total_memories"], 1)

    def test_consolidate_and_query(self):
        self.service.ingest_text("project memory architecture", source="note-a")
        self.service.ingest_text("agent reliability and memory", source="note-b")

        consolidated = self.service.consolidate()
        query = self.service.query("What do we know?")
        memories = self.service.list_memories()

        self.assertEqual(consolidated["status"], "consolidated")
        self.assertIn("Answer to:", query["answer"])
        self.assertEqual(len(memories), 2)
        self.assertTrue(any(memory["consolidated"] for memory in memories))

    def test_ingest_file_and_clear(self):
        file_path = self.inbox / "sample.txt"
        file_path.write_text("file based ingestion", encoding="utf-8")

        result = self.service.ingest_file(file_path)
        cleared = self.service.clear()

        self.assertEqual(result["status"], "stored")
        self.assertEqual(cleared["status"], "cleared")
        self.assertFalse(file_path.exists())
        self.assertEqual(self.service.status()["total_memories"], 0)

    def test_duplicate_file_ingestion_returns_existing_memory(self):
        file_path = self.inbox / "duplicate.txt"
        file_path.write_text("same content for duplicate test", encoding="utf-8")

        first = self.service.ingest_file(file_path)
        second = self.service.ingest_file(file_path)

        self.assertEqual(first["status"], "stored")
        self.assertEqual(second["status"], "duplicate")
        self.assertIsNotNone(second["memory"])
        self.assertEqual(first["memory"]["id"], second["memory"]["id"])

    def test_query_fallback_when_model_claims_no_memories(self):
        service = MemoryService(db=self.db, llm=BadAnswerLLM())
        service.ingest_text("memory systems need consolidation", source="note-x")
        result = service.query("What do we know?")

        self.assertIn("[Memory", result["answer"])
        self.assertNotIn("[Memory 0]", result["answer"])


if __name__ == "__main__":
    unittest.main()
