"""Registry of product modules.

A module counts as available only when the API serves the route that powers it. Nothing here has
to be switched on by hand, so the interface cannot advertise a feature that does not exist.
"""

from dataclasses import dataclass

from fastapi import FastAPI

from app.schemas.system import ModuleStatus


@dataclass(frozen=True)
class Module:
    id: str
    name: str
    phase: int
    route: str


MODULES = (
    Module("datasets", "Dataset Explorer", 2, "/api/v1/datasets/upload"),
    Module("analysis", "Statistical Analysis", 3, "/api/v1/analysis/descriptive"),
    Module("assumptions", "Assumption Checks", 5, "/api/v1/assumptions/check"),
    Module("recommendations", "Test Recommendation", 6, "/api/v1/recommendations"),
    Module("diagnostics", "Diagnostics", 7, "/api/v1/diagnostics"),
    Module("reports", "Reports", 8, "/api/v1/reports/generate"),
)

# Identifiers of the checks a user can run. Phase 5 adds the first entries.
ASSUMPTION_CHECKS: tuple[str, ...] = ()


def module_statuses(app: FastAPI) -> list[ModuleStatus]:
    served = app.openapi()["paths"]
    return [
        ModuleStatus(id=m.id, name=m.name, phase=m.phase, available=m.route in served)
        for m in MODULES
    ]
