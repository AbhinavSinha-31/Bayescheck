import platform
from importlib.metadata import version

from fastapi import APIRouter, Request

from app import __version__
from app.api.dependencies import DatabaseDep, SettingsDep
from app.core.modules import module_statuses
from app.schemas.error import ErrorResponse
from app.schemas.system import HealthResponse, SystemInfoResponse

router = APIRouter(tags=["system"])

# The packages that can change a numerical result.
REPORTED_PACKAGES = ("numpy", "pandas", "scipy", "statsmodels", "scikit-learn")


@router.get(
    "/health",
    summary="Check that the API and its storage work",
    responses={503: {"model": ErrorResponse, "description": "Workspace storage is unavailable"}},
)
def health(database: DatabaseDep) -> HealthResponse:
    database.check()
    return HealthResponse(status="ok", version=__version__)


@router.get("/system/info", summary="Report software versions and which modules are available")
def system_info(request: Request, settings: SettingsDep) -> SystemInfoResponse:
    return SystemInfoResponse(
        version=__version__,
        environment=settings.environment,
        python_version=platform.python_version(),
        packages={name: version(name) for name in REPORTED_PACKAGES},
        modules=module_statuses(request.app),
    )
