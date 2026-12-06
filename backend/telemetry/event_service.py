from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional
from collections import deque
import logging

from telemetry.schemas import (
    TelemetryEventInput,
    AdminOverviewResponse,
    AdminOverviewKPIs,
    AdminUsageResponse,
    AdminHealthResponse,
    AdminErrorsResponse,
    DependencyHealth,
    TopItem,
    ErrorItem,
)
from telemetry.sanitization import hash_identifier, sanitize_properties

logger = logging.getLogger("telemetry.event_service")

# Fallback ring buffer for in-memory persistence when MongoDB is offline
_in_memory_event_buffer = deque(maxlen=2000)

def _get_collection():
    try:
        from database import telemetry_events_collection
        return telemetry_events_collection
    except Exception as e:
        logger.warning(f"Failed to access telemetry_events_collection: {e}")
        return None


def record_event(event: TelemetryEventInput) -> bool:
    """
    Ingests a single validated event into telemetry_events.
    Completely failure-isolated: never raises exceptions to calling code.
    """
    try:
        doc = {
            "event_name": event.event_name,
            "category": event.category,
            "session_id": event.session_id,
            "anonymous_id": event.anonymous_id,
            "user_hash": hash_identifier(event.user_id) if event.user_id else None,
            "timestamp": event.timestamp or datetime.now(timezone.utc),
            "properties": sanitize_properties(event.properties),
            "ingested_at": datetime.now(timezone.utc),
        }

        col = _get_collection()
        if col is not None:
            col.insert_one(doc)
            return True
        else:
            # Fallback to bounded ring buffer
            _in_memory_event_buffer.append(doc)
            return True
    except Exception as e:
        logger.warning(f"[Telemetry Failure Isolated] Could not persist event {event.event_name}: {e}")
        try:
            # Safe memory buffer fallback
            _in_memory_event_buffer.append({
                "event_name": event.event_name,
                "category": event.category,
                "session_id": event.session_id,
                "anonymous_id": event.anonymous_id,
                "user_hash": hash_identifier(event.user_id) if event.user_id else None,
                "timestamp": event.timestamp or datetime.now(timezone.utc),
                "properties": sanitize_properties(event.properties),
                "ingested_at": datetime.now(timezone.utc),
            })
        except Exception:
            pass
        return False


def record_batch(events: List[TelemetryEventInput]) -> int:
    """
    Ingests a batch of events with MongoDB bulk insert.
    Returns the number of events safely recorded.
    """
    if not events:
        return 0

    docs = []
    now_utc = datetime.now(timezone.utc)
    for ev in events:
        docs.append({
            "event_name": ev.event_name,
            "category": ev.category,
            "session_id": ev.session_id,
            "anonymous_id": ev.anonymous_id,
            "user_hash": hash_identifier(ev.user_id) if ev.user_id else None,
            "timestamp": ev.timestamp or now_utc,
            "properties": sanitize_properties(ev.properties),
            "ingested_at": now_utc,
        })

    try:
        col = _get_collection()
        if col is not None:
            res = col.insert_many(docs, ordered=False)
            return len(res.inserted_ids)
        else:
            for d in docs:
                _in_memory_event_buffer.append(d)
            return len(docs)
    except Exception as e:
        logger.warning(f"[Telemetry Failure Isolated] Batch insert failed: {e}")
        try:
            for d in docs:
                _in_memory_event_buffer.append(d)
            return len(docs)
        except Exception:
            return 0


# ── Aggregations for Admin Dashboard ──────────────────────────────────────────

def get_admin_overview(days: int = 7) -> AdminOverviewResponse:
    col = _get_collection()
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=days)

    total_events = 0
    unique_users_24h = set()
    unique_users_7d = set()
    unique_users_30d = set()
    page_counts: Dict[str, int] = {}
    feature_counts: Dict[str, int] = {}
    upload_started = 0
    upload_completed = 0

    # Read from DB if available, else from in-memory buffer
    events_cursor = []
    if col is not None:
        try:
            events_cursor = list(col.find({"timestamp": {"$gte": now - timedelta(days=max(days, 30))}}))
        except Exception as e:
            logger.warning(f"Error querying telemetry_events: {e}")
            events_cursor = list(_in_memory_event_buffer)
    else:
        events_cursor = list(_in_memory_event_buffer)

    one_day_ago = now - timedelta(days=1)
    seven_days_ago = now - timedelta(days=7)

    for doc in events_cursor:
        ts = doc.get("timestamp")
        if not ts:
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)

        user_ident = doc.get("user_hash") or doc.get("anonymous_id") or doc.get("session_id")

        if ts >= one_day_ago and user_ident:
            unique_users_24h.add(user_ident)
        if ts >= seven_days_ago and user_ident:
            unique_users_7d.add(user_ident)
        if user_ident:
            unique_users_30d.add(user_ident)

        if ts >= since:
            total_events += 1
            ename = doc.get("event_name", "")
            feature_counts[ename] = feature_counts.get(ename, 0) + 1

            props = doc.get("properties", {})
            if ename == "page_viewed":
                p = props.get("page") or props.get("path", "Unknown")
                page_counts[p] = page_counts.get(p, 0) + 1
            elif ename == "document_upload_started":
                upload_started += 1
            elif ename == "document_upload_completed":
                upload_completed += 1

    # Fetch live system metrics for API stats
    try:
        from telemetry.metrics import get_metrics_snapshot
        sys_snap = get_metrics_snapshot(days=days)
        total_req = sys_snap.get("total_requests", 0)
        succ_rate = sys_snap.get("success_rate", 100.0)
        err_rate = sys_snap.get("error_rate", 0.0)
        avg_lat = sys_snap.get("avg_latency_ms", 0.0)
        p95_lat = sys_snap.get("p95_latency_ms", 0.0)
    except Exception:
        total_req, succ_rate, err_rate, avg_lat, p95_lat = 0, 100.0, 0.0, 0.0, 0.0

    upload_rate = (upload_completed / upload_started * 100.0) if upload_started > 0 else 0.0

    top_pages = [TopItem(name=k, count=v) for k, v in sorted(page_counts.items(), key=lambda x: x[1], reverse=True)[:5]]
    top_features = [TopItem(name=k, count=v) for k, v in sorted(feature_counts.items(), key=lambda x: x[1], reverse=True)[:5]]

    return AdminOverviewResponse(
        time_window_days=days,
        kpis=AdminOverviewKPIs(
            dau=len(unique_users_24h),
            wau=len(unique_users_7d),
            mau=len(unique_users_30d),
            total_events=total_events,
            total_api_requests=total_req,
            api_success_rate=succ_rate,
            api_error_rate=err_rate,
            avg_latency_ms=avg_lat,
            p95_latency_ms=p95_lat,
            upload_completion_rate=round(upload_rate, 1),
        ),
        top_pages=top_pages,
        top_features=top_features,
        recent_events_count=total_events,
    )


def get_admin_usage(days: int = 7) -> AdminUsageResponse:
    col = _get_collection()
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=days)

    events_cursor = []
    if col is not None:
        try:
            events_cursor = list(col.find({"timestamp": {"$gte": since}}))
        except Exception:
            events_cursor = list(_in_memory_event_buffer)
    else:
        events_cursor = list(_in_memory_event_buffer)

    daily_users: Dict[str, set] = {}
    event_counts: Dict[str, int] = {}
    feature_adoption: Dict[str, int] = {
        "Document Upload": 0,
        "AI Chat Assistant": 0,
        "GST Invoicing": 0,
        "Financial Insights": 0,
        "Budgets": 0,
        "Reminders": 0,
    }

    # Workflow tracking
    workflows = {
        "upload": {"started": 0, "completed": 0, "failed": 0},
        "ai_chat": {"started": 0, "completed": 0, "failed": 0},
        "gst_portal": {"started": 0, "completed": 0, "failed": 0},
    }

    for d in events_cursor:
        ts = d.get("timestamp")
        if not ts:
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)

        day_str = ts.strftime("%Y-%m-%d")
        if day_str not in daily_users:
            daily_users[day_str] = set()

        u = d.get("user_hash") or d.get("anonymous_id") or d.get("session_id")
        if u:
            daily_users[day_str].add(u)

        ename = d.get("event_name", "")
        event_counts[ename] = event_counts.get(ename, 0) + 1

        # Classify feature adoption
        if "upload" in ename:
            feature_adoption["Document Upload"] += 1
            if ename == "document_upload_started":
                workflows["upload"]["started"] += 1
            elif ename == "document_upload_completed":
                workflows["upload"]["completed"] += 1
            elif ename == "document_upload_failed":
                workflows["upload"]["failed"] += 1
        elif "ai_chat" in ename:
            feature_adoption["AI Chat Assistant"] += 1
            if ename == "ai_chat_message_sent":
                workflows["ai_chat"]["started"] += 1
            elif ename == "ai_chat_response_received":
                workflows["ai_chat"]["completed"] += 1
            elif ename == "ai_chat_request_failed":
                workflows["ai_chat"]["failed"] += 1
        elif "gst" in ename:
            feature_adoption["GST Invoicing"] += 1
            if ename == "gst_invoice_uploaded":
                workflows["gst_portal"]["completed"] += 1
            elif ename == "gst_extraction_failed":
                workflows["gst_portal"]["failed"] += 1
        elif "insights" in ename or "alert" in ename:
            feature_adoption["Financial Insights"] += 1
        elif "budget" in ename:
            feature_adoption["Budgets"] += 1
        elif "reminder" in ename:
            feature_adoption["Reminders"] += 1

    trend = [
        {"date": date_k, "active_users": len(u_set)}
        for date_k, u_set in sorted(daily_users.items())
    ]

    event_list = [
        TopItem(name=k, count=v)
        for k, v in sorted(event_counts.items(), key=lambda x: x[1], reverse=True)
    ]

    return AdminUsageResponse(
        time_window_days=days,
        daily_active_users_trend=trend,
        event_counts_by_name=event_list,
        feature_adoption=feature_adoption,
        workflow_conversion=workflows,
    )


def get_admin_system_health(days: int = 7) -> AdminHealthResponse:
    from telemetry.metrics import get_metrics_snapshot
    snapshot = get_metrics_snapshot(days=days)

    deps = [
        DependencyHealth(
            name="Gemini AI (Extraction & RAG)",
            total_calls=snapshot.get("gemini_total", 0),
            avg_latency_ms=snapshot.get("gemini_avg_ms", 0.0),
            error_count=snapshot.get("gemini_errors", 0),
            success_rate=snapshot.get("gemini_success_rate", 100.0),
        ),
        DependencyHealth(
            name="OCR Processing (Tesseract/PIL)",
            total_calls=snapshot.get("ocr_total", 0),
            avg_latency_ms=snapshot.get("ocr_avg_ms", 0.0),
            error_count=snapshot.get("ocr_errors", 0),
            success_rate=snapshot.get("ocr_success_rate", 100.0),
        ),
        DependencyHealth(
            name="MongoDB Atlas",
            total_calls=snapshot.get("db_total", 0),
            avg_latency_ms=snapshot.get("db_avg_ms", 0.0),
            error_count=snapshot.get("db_errors", 0),
            success_rate=snapshot.get("db_success_rate", 100.0),
        ),
        DependencyHealth(
            name="Telegram Webhook",
            total_calls=snapshot.get("telegram_total", 0),
            avg_latency_ms=snapshot.get("telegram_avg_ms", 0.0),
            error_count=snapshot.get("telegram_errors", 0),
            success_rate=snapshot.get("telegram_success_rate", 100.0),
        ),
    ]

    # Active operational alerts
    alerts = []
    if snapshot.get("error_rate", 0.0) > 5.0:
        alerts.append({
            "severity": "high",
            "type": "HIGH_ERROR_RATE",
            "message": f"API error rate is {snapshot.get('error_rate'):.1f}%, exceeding the 5.0% threshold."
        })
    if snapshot.get("p95_latency_ms", 0.0) > 3000:
        alerts.append({
            "severity": "medium",
            "type": "HIGH_LATENCY",
            "message": f"P95 latency is {snapshot.get('p95_latency_ms'):.0f}ms, exceeding 3000ms threshold."
        })
    if snapshot.get("gemini_errors", 0) > 5 and snapshot.get("gemini_success_rate", 100.0) < 85.0:
        alerts.append({
            "severity": "high",
            "type": "GEMINI_FAILURE_SPIKE",
            "message": f"Gemini API success rate dropped to {snapshot.get('gemini_success_rate'):.1f}%."
        })
    if snapshot.get("db_errors", 0) > 0:
        alerts.append({
            "severity": "high",
            "type": "MONGODB_CONNECTION_ERROR",
            "message": "MongoDB recorded operation failures or connection timeouts."
        })

    return AdminHealthResponse(
        time_window_days=days,
        total_requests=snapshot.get("total_requests", 0),
        avg_latency_ms=snapshot.get("avg_latency_ms", 0.0),
        p95_latency_ms=snapshot.get("p95_latency_ms", 0.0),
        error_rate_percent=snapshot.get("error_rate", 0.0),
        dependencies=deps,
        status_code_distribution=snapshot.get("status_codes", {"200": 0}),
        active_alerts=alerts,
    )


def get_admin_errors(days: int = 7) -> AdminErrorsResponse:
    col = _get_collection()
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=days)

    events_cursor = []
    if col is not None:
        try:
            events_cursor = list(col.find({
                "timestamp": {"$gte": since},
                "category": {"$in": ["error", "exception"]}
            }))
        except Exception:
            events_cursor = [
                d for d in _in_memory_event_buffer
                if d.get("category") in ["error", "exception"]
            ]
    else:
        events_cursor = [
            d for d in _in_memory_event_buffer
            if d.get("category") in ["error", "exception"]
        ]

    be_errs: Dict[str, Dict[str, Any]] = {}
    fe_errs: Dict[str, Dict[str, Any]] = {}

    for d in events_cursor:
        ename = d.get("event_name", "")
        props = d.get("properties", {})
        ts_str = d.get("timestamp", now).strftime("%Y-%m-%d %H:%M:%S")
        err_type = props.get("error_type") or props.get("error") or "UnknownError"

        target_dict = fe_errs if ename == "frontend_error" else be_errs
        if err_type not in target_dict:
            target_dict[err_type] = {
                "count": 0,
                "last_occurred": ts_str,
                "sample_context": {k: v for k, v in props.items() if k != "error"}
            }
        target_dict[err_type]["count"] += 1
        target_dict[err_type]["last_occurred"] = ts_str

    be_list = [
        ErrorItem(
            error_type=k,
            count=v["count"],
            last_occurred=v["last_occurred"],
            sample_context=v["sample_context"]
        )
        for k, v in sorted(be_errs.items(), key=lambda x: x[1]["count"], reverse=True)
    ]

    fe_list = [
        ErrorItem(
            error_type=k,
            count=v["count"],
            last_occurred=v["last_occurred"],
            sample_context=v["sample_context"]
        )
        for k, v in sorted(fe_errs.items(), key=lambda x: x[1]["count"], reverse=True)
    ]

    return AdminErrorsResponse(
        time_window_days=days,
        total_errors=len(events_cursor),
        backend_errors=be_list,
        frontend_errors=fe_list,
    )


def get_recent_events(limit: int = 50, page: int = 1, event_name: Optional[str] = None, category: Optional[str] = None) -> Dict[str, Any]:
    col = _get_collection()
    limit = min(max(1, limit), 100)
    skip = (max(1, page) - 1) * limit

    query = {}
    if event_name:
        query["event_name"] = event_name
    if category:
        query["category"] = category

    total = 0
    records = []

    if col is not None:
        try:
            total = col.count_documents(query)
            cursor = col.find(query).sort("timestamp", -1).skip(skip).limit(limit)
            for doc in cursor:
                doc["id"] = str(doc.pop("_id", ""))
                if isinstance(doc.get("timestamp"), datetime):
                    doc["timestamp"] = doc["timestamp"].isoformat()
                if isinstance(doc.get("ingested_at"), datetime):
                    doc["ingested_at"] = doc["ingested_at"].isoformat()
                records.append(doc)
            return {"total": total, "page": page, "limit": limit, "events": records}
        except Exception as e:
            logger.warning(f"Error fetching recent events from DB: {e}")

    # Fallback to buffer
    filtered = [
        d for d in _in_memory_event_buffer
        if (not event_name or d.get("event_name") == event_name) and (not category or d.get("category") == category)
    ]
    total = len(filtered)
    for doc in list(reversed(filtered))[skip:skip + limit]:
        d_copy = dict(doc)
        if isinstance(d_copy.get("timestamp"), datetime):
            d_copy["timestamp"] = d_copy["timestamp"].isoformat()
        if isinstance(d_copy.get("ingested_at"), datetime):
            d_copy["ingested_at"] = d_copy["ingested_at"].isoformat()
        records.append(d_copy)

    return {"total": total, "page": page, "limit": limit, "events": records}

