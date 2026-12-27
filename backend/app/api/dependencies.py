from typing import Annotated

from fastapi import Depends, Request

from app.core.config import Settings
from app.core.exceptions import HostNotAllowedError
from app.services.dataset_service import DatasetService
from app.services.workspace_service import WorkspaceService
from app.storage.database import Database


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_database(request: Request) -> Database:
    database: Database = request.app.state.database
    return database


SettingsDep = Annotated[Settings, Depends(get_settings)]
DatabaseDep = Annotated[Database, Depends(get_database)]


def get_workspace_service(database: DatabaseDep) -> WorkspaceService:
    return WorkspaceService(database)


WorkspaceServiceDep = Annotated[WorkspaceService, Depends(get_workspace_service)]


def get_dataset_service(request: Request) -> DatasetService:
    service: DatasetService = request.app.state.dataset_service
    return service


DatasetServiceDep = Annotated[DatasetService, Depends(get_dataset_service)]


def require_known_host(request: Request, settings: SettingsDep) -> None:
    if request.url.hostname not in settings.allowed_hosts:
        raise HostNotAllowedError("This address is not allowed to use the API.")
