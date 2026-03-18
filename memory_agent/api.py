from __future__ import annotations

from functools import lru_cache

from fastapi import FastAPI, HTTPException

from memory_agent.config import settings
from memory_agent.diagnosis import HistoricalDiagnosisService
from memory_agent.models import ConsolidateRequest, DiagnosisRequest, HistoricalCaseImportRequest, HistoricalIngestRequest


@lru_cache(maxsize=1)
def get_service() -> HistoricalDiagnosisService:
    return HistoricalDiagnosisService()


app = FastAPI(title=settings.app_name)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/status")
def status() -> dict:
    return get_service().db.status().model_dump()


@app.get("/memories")
def list_memories() -> list[dict]:
    return get_service().list_memories()


@app.post("/ingest")
def ingest_case(payload: HistoricalIngestRequest) -> dict:
    try:
        return get_service().ingest_case(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/memories")
def create_structured_memory(payload: HistoricalCaseImportRequest) -> dict:
    try:
        return get_service().import_structured_case(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/memories/seed")
def seed_memories() -> dict:
    return get_service().seed_sample_cases()


@app.post("/consolidate")
def consolidate(payload: ConsolidateRequest | None = None) -> dict:
    return get_service().consolidate(payload or ConsolidateRequest())


@app.get("/patterns")
def list_patterns() -> list[dict]:
    return get_service().list_patterns()


@app.post("/diagnose")
def diagnose(payload: DiagnosisRequest) -> dict:
    try:
        return get_service().diagnose(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/runs")
def list_runs() -> list[dict]:
    return get_service().list_runs()


@app.delete("/data")
def clear_all() -> dict:
    return get_service().clear_all()
