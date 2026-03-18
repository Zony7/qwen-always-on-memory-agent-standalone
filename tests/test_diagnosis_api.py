import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from memory_agent import api
from memory_agent.db import MemoryDB
from memory_agent.diagnosis import HistoricalDiagnosisService


class DiagnosisApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.original_get_service = api.get_service
        db = MemoryDB(self.root / "memory.db")
        api.get_service.cache_clear()
        api.get_service = lambda: HistoricalDiagnosisService(db=db)  # type: ignore[assignment]
        self.client = TestClient(api.app)

    def tearDown(self):
        self.client.close()
        api.get_service = self.original_get_service  # type: ignore[assignment]
        api.get_service.cache_clear()
        self.temp_dir.cleanup()

    def test_seed_ingest_and_diagnose_api(self):
        seed = self.client.post("/memories/seed")
        self.assertEqual(seed.status_code, 200)
        self.assertGreaterEqual(seed.json()["inserted"], 8)

        consolidate = self.client.post("/consolidate")
        self.assertIn(consolidate.status_code, {200})
        self.assertGreaterEqual(consolidate.json()["created"], 4)
        self.assertFalse(consolidate.json()["llm_used"])

        response = self.client.post(
            "/diagnose",
            json={
                "question": "发布后服务 5xx 激增，健康检查失败",
                "incident_snapshot": {
                    "title": "发布后服务异常",
                    "products": ["ACK", "SLB"],
                    "symptoms": ["5xx 激增", "健康检查失败"],
                    "recent_changes": ["Ingress 配置变更"],
                    "evidence": ["异常集中于新版本实例"],
                },
                "use_llm": False,
                "use_rag": False,
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["top_hypotheses"])
        self.assertTrue(payload["retrieved_memories"])


if __name__ == "__main__":
    unittest.main()
