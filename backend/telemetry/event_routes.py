from fastapi import APIRouter, Depends, HTTPException, Query, status, Request
from typing import Optional, Union, List, Dict, Any

from auth_deps import get_admin_user
from telemetry.schemas import (
    TelemetryEventInput,
    TelemetryBatchInput,
    AdminOverviewResponse,
    AdminUsageResponse,
    AdminHealthResponse,
    AdminErrorsResponse,
)
from telemetry.event_service import (
    record_event,
    record_batch,
    get_admin_overview,
    get_admin_usage,
    get_admin_system_health,
    get_admin_errors,
    get_recent_events,
)

router = APIRouter()


# ── Public Ingestion Endpoint (Telemetry Failure-Isolated) ────────────────────

@router.post("/telemetry/events", status_code=status.HTTP_200_OK)
async def ingest_telemetry_events(payload: Union[TelemetryBatchInput, TelemetryEventInput]):
    """
    Ingests validated telemetry events from frontend or system clients.
    Rejects forbidden properties and unknown event names via Pydantic validation.
    Guarantees non-blocking, isolated execution.
    """
    try:
        if isinstance(payload, TelemetryBatchInput):
            count = record_batch(payload.events)
            return {"success": True, "count": count}
        else:
            ok = record_event(payload)
            return {"success": ok, "count": 1 if ok else 0}
    except Exception:
        # Failure isolation: never crash the client on telemetry ingestion issues
        return {"success": False, "count": 0}


# ── Protected Administrator Observability Endpoints ───────────────────────────

@router.get("/admin/telemetry/auth-check")
async def check_admin_telemetry_auth(admin_user: dict = Depends(get_admin_user)):
    """Verifies whether the current bearer token has administrator authorization."""
    return {
        "authorized": True,
        "identity": admin_user.get("email") or admin_user.get("uid") or "admin",
        "role": admin_user.get("role", "admin"),
    }


@router.get("/admin/telemetry/overview", response_model=AdminOverviewResponse)
async def admin_telemetry_overview(
    days: int = Query(7, ge=1, le=90, description="Time window in days"),
    admin_user: dict = Depends(get_admin_user),
):
    """Returns top-level KPIs, DAU/WAU/MAU, and popular features for the admin dashboard."""
    return get_admin_overview(days=days)


@router.get("/admin/telemetry/usage", response_model=AdminUsageResponse)
async def admin_telemetry_usage(
    days: int = Query(7, ge=1, le=90, description="Time window in days"),
    admin_user: dict = Depends(get_admin_user),
):
    """Returns active user trends, feature adoption breakdowns, and workflow conversion rates."""
    return get_admin_usage(days=days)


@router.get("/admin/telemetry/health", response_model=AdminHealthResponse)
async def admin_telemetry_health(
    days: int = Query(7, ge=1, le=90, description="Time window in days"),
    admin_user: dict = Depends(get_admin_user),
):
    """Returns system performance metrics, p95 latency, and external dependency health."""
    return get_admin_system_health(days=days)


@router.get("/admin/telemetry/errors", response_model=AdminErrorsResponse)
async def admin_telemetry_errors(
    days: int = Query(7, ge=1, le=90, description="Time window in days"),
    admin_user: dict = Depends(get_admin_user),
):
    """Returns aggregated frontend runtime errors and backend exceptions."""
    return get_admin_errors(days=days)


@router.get("/admin/telemetry/events")
async def admin_telemetry_events(
    limit: int = Query(50, ge=1, le=100),
    page: int = Query(1, ge=1),
    event_name: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    admin_user: dict = Depends(get_admin_user),
):
    """Returns a paginated list of recent sanitized telemetry events."""
    return get_recent_events(limit=limit, page=page, event_name=event_name, category=category)

