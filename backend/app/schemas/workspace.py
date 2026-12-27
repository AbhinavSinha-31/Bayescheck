from datetime import datetime
from typing import Literal

from pydantic import BaseModel

DatasetStatus = Literal["processing", "ready", "failed"]
AnalysisStatus = Literal["pending", "completed", "failed"]


class DatasetRecord(BaseModel):
    id: str
    name: str
    rows: int
    columns: int
    missing_cells: int
    status: DatasetStatus
    uploaded_at: datetime


class AnalysisRecord(BaseModel):
    id: str
    name: str
    method: str
    status: AnalysisStatus
    created_at: datetime


class AnalysisCounts(BaseModel):
    total: int
    pending: int
    completed: int
    failed: int


class WorkspaceSummary(BaseModel):
    current_dataset: DatasetRecord | None
    analyses: AnalysisCounts
    available_checks: int
    recent_datasets: list[DatasetRecord]
    recent_analyses: list[AnalysisRecord]
