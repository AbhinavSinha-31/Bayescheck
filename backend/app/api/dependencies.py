from typing import Annotated

from fastapi import Depends, Request

from app.core.config import Settings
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
