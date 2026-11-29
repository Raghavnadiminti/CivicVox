from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.database import DatabaseManager
from app.schemas.complaint import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(request: Request) -> JSONResponse:
    """Return service health and live MongoDB connectivity status."""
    settings = get_settings()
    manager: DatabaseManager | None = getattr(request.app.state, "db_manager", None)

    db_connected = False
    if manager is not None:
        try:
            db_connected = await manager.ping()
        except Exception:
            db_connected = False

    payload = HealthResponse(
        status="ok" if db_connected else "degraded",
        service=settings.app_name,
        version=settings.app_version,
        database="connected" if db_connected else "disconnected",
        timestamp=datetime.now(UTC),
    )
    http_status = status.HTTP_200_OK if db_connected else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=http_status, content=payload.model_dump(mode="json"))
