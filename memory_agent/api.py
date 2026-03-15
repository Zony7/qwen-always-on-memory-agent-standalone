from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from functools import lru_cache

from fastapi import FastAPI, HTTPException

from memory_agent.config import settings
from memory_agent.models import IngestRequest, QueryRequest
from memory_agent.service import MemoryService
from memory_agent.watcher import consolidation_loop, watch_inbox

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

@lru_cache(maxsize=1)
def get_service() -> MemoryService:
    return MemoryService()


@asynccontextmanager
async def lifespan(_: FastAPI):
    service = get_service()
    watcher_task = asyncio.create_task(watch_inbox(service))
    consolidation_task = asyncio.create_task(consolidation_loop(service))
    try:
        yield
    finally:
        watcher_task.cancel()
        consolidation_task.cancel()
        await asyncio.gather(watcher_task, consolidation_task, return_exceptions=True)


app = FastAPI(title=settings.app_name, lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/status")
def status() -> dict:
    return get_service().status()


@app.get("/memories")
def memories() -> list[dict]:
    return get_service().list_memories()


@app.post("/ingest")
def ingest(payload: IngestRequest) -> dict:
    service = get_service()
    try:
        if payload.file_path:
            return service.ingest_file(payload.file_path)
        if payload.text:
            return service.ingest_text(payload.text, source=payload.source)
        raise HTTPException(status_code=400, detail="text or file_path is required")
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/query")
def query(payload: QueryRequest) -> dict:
    service = get_service()
    try:
        return service.query(payload.question)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/consolidate")
def consolidate() -> dict:
    return get_service().consolidate()


@app.delete("/memories/{memory_id}")
def delete_memory(memory_id: int) -> dict:
    return get_service().delete_memory(memory_id)


@app.post("/clear")
def clear() -> dict:
    return get_service().clear()
