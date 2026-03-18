from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class HistoricalCaseMemoryCreate(BaseModel):
    title: str
    source: str = "manual"
    raw_text: str
    summary: str = ""
    pattern_hint: str = ""
    products: list[str] = Field(default_factory=list)
    resource_types: list[str] = Field(default_factory=list)
    symptoms: list[str] = Field(default_factory=list)
    error_codes: list[str] = Field(default_factory=list)
    impact_scope: str = ""
    trigger_conditions: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    preconditions: list[str] = Field(default_factory=list)
    root_cause: str = ""
    verification_steps: list[str] = Field(default_factory=list)
    fix_actions: list[str] = Field(default_factory=list)
    signature: str = ""


class HistoricalCaseMemoryRecord(HistoricalCaseMemoryCreate):
    id: int
    consolidated: bool = False
    created_at: datetime


class PatternConsolidationCreate(BaseModel):
    title: str
    pattern: str = ""
    summary: str
    insight: str
    source_ids: list[int]
    signals: list[str] = Field(default_factory=list)


class PatternConsolidationRecord(PatternConsolidationCreate):
    id: int
    created_at: datetime


class HistoricalIngestRequest(BaseModel):
    title: str = ""
    raw_text: str
    source: str = "manual"
    use_llm: bool = True


class HistoricalCaseImportRequest(HistoricalCaseMemoryCreate):
    pass


class ConsolidateRequest(BaseModel):
    use_llm: bool = False
    max_groups: int = 8


class DiagnosisRequest(BaseModel):
    question: str = ""
    incident_snapshot: dict[str, Any] = Field(default_factory=dict)
    top_k: int = 3
    use_llm: bool = True
    use_rag: bool = True


class DiagnosisRunRecord(BaseModel):
    id: int
    incident_title: str
    incident_snapshot: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class StatusResponse(BaseModel):
    total_memories: int
    unconsolidated: int
    consolidations: int
    total_runs: int
