from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.services.health import is_database_reachable

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict[str, str]:
    settings = get_settings()
    return {
        "status": "healthy",
        "application": settings.app_name,
        "version": settings.app_version,
    }


# A plain `def` so FastAPI runs the blocking database call in its thread pool.
@router.get("/health/db", responses={503: {"description": "Database unreachable"}})
def database_health_check(
    response: Response, session: Annotated[Session, Depends(get_db)]
) -> dict[str, str]:
    if is_database_reachable(session):
        return {"status": "healthy", "database": "reachable"}
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "unhealthy", "database": "unreachable"}
