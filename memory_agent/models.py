from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class MemoryCreate(BaseModel):
    source: str = ""
    raw_text: str
    summary: str
    entities: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    importance: float = 0.5
    content_hash: str


class MemoryRecord(MemoryCreate):
    id: int
    connections: list[dict] = Field(default_factory=list)
    consolidated: bool = False
    created_at: datetime


class ConsolidationCreate(BaseModel):
    source_ids: list[int]
    summary: str
    insight: str
    connections: list[dict] = Field(default_factory=list)


class ConsolidationRecord(BaseModel):
    id: int
    source_ids: list[int]
    summary: str
    insight: str
    created_at: datetime


class IngestRequest(BaseModel):
    text: Optional[str] = None
    source: str = "api"
    file_path: Optional[str] = None


class QueryRequest(BaseModel):
    question: str


class QueryResponse(BaseModel):
    answer: str


class StatusResponse(BaseModel):
    total_memories: int
    unconsolidated: int
    consolidations: int
    processed_files: int
