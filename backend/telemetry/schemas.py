from pydantic import BaseModel, Field, field_validator
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from telemetry.sanitization import is_allowed_event, sanitize_properties, hash_identifier

class TelemetryEventInput(BaseModel):
    event_name: str = Field(..., max_length=64, description="Allowlisted event name")
    category: str = Field(default="user_behavior", max_length=32, description="Event classification")
    session_id: str = Field(..., min_length=4, max_length=64, description="Client session identifier")
    anonymous_id: Optional[str] = Field(default=None, max_length=64, description="Pseudonymous client identifier")
    user_id: Optional[str] = Field(default=None, max_length=128, description="User ID (hashed server-side)")
    timestamp: Optional[datetime] = Field(default=None, description="ISO timestamp UTC")
    properties: Dict[str, Any] = Field(default_factory=dict, description="Sanitized metadata properties")

    @field_validator("event_name")
    def validate_event_name(cls, v):
        v = v.strip()
        if not is_allowed_event(v):
            raise ValueError(f"Event '{v}' is not in the allowlisted telemetry catalogue")
        return v

    @field_validator("properties")
    def sanitize_props(cls, v):
        return sanitize_properties(v)


class TelemetryBatchInput(BaseModel):
    events: List[TelemetryEventInput] = Field(..., max_length=50, description="Batch of up to 50 telemetry events")


class TelemetryEventRecord(BaseModel):
    id: Optional[str] = None
    event_name: str
    category: str
    session_id: str
    anonymous_id: Optional[str] = None
    user_hash: Optional[str] = None
    timestamp: datetime
    properties: Dict[str, Any] = Field(default_factory=dict)
    ingested_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AdminOverviewKPIs(BaseModel):
    dau: int = 0
    wau: int = 0
    mau: int = 0
    total_events: int = 0
    total_api_requests: int = 0
    api_success_rate: float = 100.0
    api_error_rate: float = 0.0
    avg_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    upload_completion_rate: float = 100.0


class TopItem(BaseModel):
    name: str
    count: int


class AdminOverviewResponse(BaseModel):
    time_window_days: int
    kpis: AdminOverviewKPIs
    top_pages: List[TopItem]
    top_features: List[TopItem]
    recent_events_count: int


class AdminUsageResponse(BaseModel):
    time_window_days: int
    daily_active_users_trend: List[Dict[str, Any]]
    event_counts_by_name: List[TopItem]
    feature_adoption: Dict[str, int]
    workflow_conversion: Dict[str, Any]


class DependencyHealth(BaseModel):
    name: str
    total_calls: int
    avg_latency_ms: float
    error_count: int
    success_rate: float


class AdminHealthResponse(BaseModel):
    time_window_days: int
    total_requests: int
    avg_latency_ms: float
    p95_latency_ms: float
    error_rate_percent: float
    dependencies: List[DependencyHealth]
    status_code_distribution: Dict[str, int]
    active_alerts: List[Dict[str, Any]]


class ErrorItem(BaseModel):
    error_type: str
    count: int
    last_occurred: str
    sample_context: Dict[str, Any] = Field(default_factory=dict)


class AdminErrorsResponse(BaseModel):
    time_window_days: int
    total_errors: int
    backend_errors: List[ErrorItem]
    frontend_errors: List[ErrorItem]

