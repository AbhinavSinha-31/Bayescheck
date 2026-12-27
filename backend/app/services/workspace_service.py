"""Summarises the state of the workspace for the Overview page."""

from app.core.modules import ASSUMPTION_CHECKS
from app.schemas.workspace import (
    AnalysisCounts,
    AnalysisRecord,
    DatasetRecord,
    WorkspaceSummary,
)
from app.storage.database import Database

RECENT_LIMIT = 5


class WorkspaceService:
    def __init__(self, database: Database) -> None:
        self._database = database

    def summary(self) -> WorkspaceSummary:
        with self._database.connect() as connection:
            datasets = [
                DatasetRecord.model_validate(dict(row))
                for row in connection.execute(
                    "SELECT * FROM datasets ORDER BY uploaded_at DESC, id LIMIT ?", (RECENT_LIMIT,)
                )
            ]
            # The current dataset is the newest one that loaded successfully.
            current = connection.execute(
                "SELECT * FROM datasets WHERE status = 'ready' "
                "ORDER BY uploaded_at DESC, id LIMIT 1"
            ).fetchone()
            analyses = [
                AnalysisRecord.model_validate(dict(row))
                for row in connection.execute(
                    "SELECT * FROM analyses ORDER BY created_at DESC, id LIMIT ?", (RECENT_LIMIT,)
                )
            ]
            counts: dict[str, int] = {
                row["status"]: row["n"]
                for row in connection.execute(
                    "SELECT status, COUNT(*) AS n FROM analyses GROUP BY status"
                )
            }
        return WorkspaceSummary(
            current_dataset=DatasetRecord.model_validate(dict(current)) if current else None,
            analyses=AnalysisCounts(
                total=sum(counts.values()),
                pending=counts.get("pending", 0),
                completed=counts.get("completed", 0),
                failed=counts.get("failed", 0),
            ),
            available_checks=len(ASSUMPTION_CHECKS),
            recent_datasets=datasets,
            recent_analyses=analyses,
        )
