from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str


class ModuleStatus(BaseModel):
    id: str
    name: str
    phase: int
    available: bool


class SystemInfoResponse(BaseModel):
    version: str
    environment: str
    python_version: str
    packages: dict[str, str]
    modules: list[ModuleStatus]
