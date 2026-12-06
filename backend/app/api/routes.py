from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_app_settings, get_db
from app.core.config import Settings
from app.schemas.request import InvestigateRequest
from app.schemas.response import (
    DeleteInvestigationResponse,
    ErrorResponse,
    HealthResponse,
    HistoryListResponse,
    InvestigationResponse,
)
from app.services.investigation_service import (
    delete_investigation_by_id,
    get_investigation_by_id,
    list_investigations,
    rerun_investigation_by_id,
    run_investigation,
)

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check(settings: Settings = Depends(get_app_settings)) -> HealthResponse:
    """Return backend health and service metadata."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        timestamp=datetime.now(timezone.utc),
    )


@router.post(
    "/investigate",
    response_model=InvestigationResponse,
    responses={400: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    tags=["Investigations"],
)
async def create_investigation(
    payload: InvestigateRequest,
    settings: Settings = Depends(get_app_settings),
    db: AsyncSession = Depends(get_db),
) -> InvestigationResponse:
    """Run a live, SSRF-safe network investigation for the submitted URL."""
    return await run_investigation(raw_url=payload.url, settings=settings, db=db)


@router.get(
    "/history",
    response_model=HistoryListResponse,
    tags=["History"],
)
async def get_history(
    search: Optional[str] = Query(default=None, max_length=255),
    status: Optional[Literal["completed", "partially_completed", "failed"]] = Query(default=None),
    sort: Literal["newest", "oldest"] = Query(default="newest"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> HistoryListResponse:
    """Return paginated investigation history with search, status filter, and sort order."""
    return await list_investigations(
        db=db,
        search=search,
        status=status,
        sort=sort,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/history/{investigation_id}",
    response_model=InvestigationResponse,
    responses={404: {"model": ErrorResponse}},
    tags=["History"],
)
async def get_history_item(
    investigation_id: str,
    db: AsyncSession = Depends(get_db),
) -> InvestigationResponse:
    """Return a single persisted investigation by ID."""
    return await get_investigation_by_id(db=db, investigation_id=investigation_id)


@router.delete(
    "/history/{investigation_id}",
    response_model=DeleteInvestigationResponse,
    responses={404: {"model": ErrorResponse}},
    tags=["History"],
)
async def delete_history_item(
    investigation_id: str,
    db: AsyncSession = Depends(get_db),
) -> DeleteInvestigationResponse:
    """Delete a persisted investigation record."""
    return await delete_investigation_by_id(db=db, investigation_id=investigation_id)


@router.post(
    "/history/{investigation_id}/rerun",
    response_model=InvestigationResponse,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    tags=["History"],
)
async def rerun_history_item(
    investigation_id: str,
    settings: Settings = Depends(get_app_settings),
    db: AsyncSession = Depends(get_db),
) -> InvestigationResponse:
    """Re-run a previously investigated URL using current validation and SSRF checks."""
    return await rerun_investigation_by_id(
        db=db,
        investigation_id=investigation_id,
        settings=settings,
    )
