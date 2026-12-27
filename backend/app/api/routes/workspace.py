from fastapi import APIRouter

from app.api.dependencies import WorkspaceServiceDep
from app.schemas.error import ErrorResponse
from app.schemas.workspace import WorkspaceSummary

router = APIRouter(prefix="/workspace", tags=["workspace"])


@router.get(
    "/summary",
    summary="Summarise datasets and analyses in the workspace",
    responses={503: {"model": ErrorResponse, "description": "Workspace storage is unavailable"}},
)
def workspace_summary(service: WorkspaceServiceDep) -> WorkspaceSummary:
    return service.summary()
