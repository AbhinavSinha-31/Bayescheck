"""Application factory. Run with ``uvicorn app.main:create_app --factory``."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.dependencies import require_known_host
from app.api.routes import datasets, system, workspace
from app.core.config import Settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import REQUEST_ID_HEADER, RequestContextMiddleware, configure_logging
from app.datasets.models import Limits
from app.services.dataset_service import DatasetService
from app.storage.database import Database
from app.storage.dataset_files import DatasetFiles


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level)
    database = Database(settings.database_path)
    dataset_service = DatasetService(
        database,
        DatasetFiles(settings.data_dir),
        Limits(
            settings.max_upload_bytes,
            settings.max_cells,
            settings.max_columns,
            settings.max_expanded_bytes,
        ),
        settings.max_storage_bytes,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        database.initialise()
        if settings.datasets_enabled:
            dataset_service.prepare()
        yield

    app = FastAPI(
        title="BayesCheck API",
        version=__version__,
        description=(
            "Statistical validation and analysis. Results are evidence to be weighed, "
            "not proof of an assumption or of causation."
        ),
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.database = database
    app.state.dataset_service = dataset_service

    register_exception_handlers(app)
    # The last middleware added runs first, so CORS headers also reach error responses.
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", REQUEST_ID_HEADER, datasets.FILENAME_HEADER],
        expose_headers=[REQUEST_ID_HEADER],
    )

    api = APIRouter(prefix="/api/v1")
    api.include_router(system.router)
    if settings.datasets_enabled:
        # The workspace summary contains dataset names, so it gets the same protection.
        local_only = [Depends(require_known_host)]
        api.include_router(workspace.router, dependencies=local_only)
        api.include_router(datasets.router, dependencies=local_only)
    else:
        api.include_router(workspace.router)
    app.include_router(api)
    return app
