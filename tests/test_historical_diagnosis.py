import tempfile
import unittest
from pathlib import Path

from memory_agent.db import MemoryDB
from memory_agent.diagnosis import HistoricalDiagnosisService
from memory_agent.models import DiagnosisRequest, HistoricalCaseImportRequest, HistoricalIngestRequest


class HistoricalDiagnosisServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.db = MemoryDB(self.root / "memory.db")
        self.service = HistoricalDiagnosisService(db=self.db)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_ingest_consolidate_and_diagnose(self):
        self.service.ingest_case(
            HistoricalIngestRequest(
                title="发布后服务异常",
                raw_text="发布后服务 5xx 激增，SLB 健康检查失败，新版本实例异常，Ingress 配置变更后出现问题。",
                use_llm=False,
            )
        )
        self.service.import_structured_case(
            HistoricalCaseImportRequest(
                title="配置变更导致健康检查失败",
                raw_text="样例",
                summary="配置变更后健康检查失败",
                pattern_hint="配置变更类故障",
                products=["ACK", "SLB"],
                symptoms=["5xx 激增", "健康检查失败"],
                trigger_conditions=["Ingress 配置变更"],
                evidence=["异常集中于新版本实例"],
                root_cause="配置变更导致探针路径不匹配。",
                verification_steps=["检查探针路径", "比对配置"],
            )
        )

        consolidated = self.service.consolidate()
        result = self.service.diagnose(
            DiagnosisRequest(
                question="发布后服务 5xx 激增，健康检查失败",
                incident_snapshot={
                    "title": "发布后服务异常",
                    "products": ["ACK", "SLB"],
                    "symptoms": ["5xx 激增", "健康检查失败"],
                    "recent_changes": ["Ingress 配置变更"],
                    "evidence": ["异常集中于新版本实例"],
                },
                use_llm=False,
                use_rag=False,
            )
        )

        self.assertEqual(consolidated["status"], "consolidated")
        self.assertTrue(result["top_hypotheses"])
        self.assertIn("配置变更", result["summary"])
        self.assertTrue(result["retrieved_memories"])

    def test_seed_samples_consolidate_into_multiple_patterns(self):
        seeded = self.service.seed_sample_cases()
        self.assertGreaterEqual(seeded["inserted"], 8)

        consolidated = self.service.consolidate()

        self.assertEqual(consolidated["status"], "consolidated")
        self.assertGreaterEqual(consolidated["created"], 4)
        self.assertGreaterEqual(len(consolidated["consolidations"]), 4)
        self.assertGreaterEqual(len(self.service.list_patterns()), 4)


if __name__ == "__main__":
    unittest.main()
