import time
from collections import deque, defaultdict
from typing import Dict, Any, List, Optional
import numpy as np

# OpenTelemetry Metrics SDK integration
try:
    from opentelemetry import metrics as otel_metrics
    _meter = otel_metrics.get_meter("finsight.telemetry.metrics", "1.0.0")
    _http_requests_counter = _meter.create_counter(
        "http_requests_total",
        description="Total HTTP requests handled by FinSight",
        unit="1",
    )
    _http_duration_histogram = _meter.create_histogram(
        "http_request_duration_ms",
        description="HTTP request duration in milliseconds",
        unit="ms",
    )
    _dependency_counter = _meter.create_counter(
        "dependency_calls_total",
        description="Total external/internal dependency calls",
        unit="1",
    )
except Exception:
    _meter = None
    _http_requests_counter = None
    _http_duration_histogram = None
    _dependency_counter = None

# In-memory bounded storage for system observability
_recent_latencies = deque(maxlen=5000)
_status_codes: Dict[str, int] = defaultdict(int)
_route_counts: Dict[str, int] = defaultdict(int)

# Bounded dependency metrics
_dependency_stats: Dict[str, Dict[str, Any]] = {
    "gemini": {"total": 0, "errors": 0, "latencies": deque(maxlen=1000)},
    "ocr": {"total": 0, "errors": 0, "latencies": deque(maxlen=1000)},
    "mongodb": {"total": 0, "errors": 0, "latencies": deque(maxlen=1000)},
    "telegram": {"total": 0, "errors": 0, "latencies": deque(maxlen=1000)},
}


def _normalize_route(path: str) -> str:
    """Normalize path to prevent high-cardinality metric labels."""
    if path.startswith("/api/gst/"):
        return "/api/gst/*"
    if path.startswith("/api/budgets/"):
        return "/api/budgets/*"
    if path.startswith("/api/insights/"):
        return "/api/insights/*"
    if path.startswith("/api/telemetry/"):
        return "/api/telemetry/*"
    if path.startswith("/api/admin/telemetry/"):
        return "/api/admin/telemetry/*"
    return path


def record_http_request(method: str, path: str, status_code: int, duration_ms: float):
    """Records an incoming HTTP request in bounded memory and OpenTelemetry instruments."""
    norm_path = _normalize_route(path)
    code_str = str(status_code)

    _recent_latencies.append(duration_ms)
    _status_codes[code_str] += 1
    _route_counts[f"{method} {norm_path}"] += 1

    # Record in OpenTelemetry with bounded labels
    if _http_requests_counter is not None:
        try:
            status_group = f"{status_code // 100}xx"
            _http_requests_counter.add(1, {
                "method": method,
                "status_group": status_group,
                "route": norm_path,
            })
            _http_duration_histogram.record(duration_ms, {
                "method": method,
                "status_group": status_group,
            })
        except Exception:
            pass


def record_dependency_call(dep_name: str, duration_ms: float, success: bool, error_type: Optional[str] = None):
    """
    Records latency and success/error of key dependencies:
    gemini, ocr, mongodb, telegram.
    """
    dep_key = dep_name.lower().strip()
    if dep_key not in _dependency_stats:
        dep_key = "other"
        if "other" not in _dependency_stats:
            _dependency_stats["other"] = {"total": 0, "errors": 0, "latencies": deque(maxlen=500)}

    stat = _dependency_stats[dep_key]
    stat["total"] += 1
    if not success:
        stat["errors"] += 1
    stat["latencies"].append(duration_ms)

    if _dependency_counter is not None:
        try:
            _dependency_counter.add(1, {
                "dependency": dep_key,
                "success": str(success).lower(),
                "error_type": error_type or "none",
            })
        except Exception:
            pass


def get_metrics_snapshot(days: int = 7) -> Dict[str, Any]:
    """Computes a live technical snapshot of system health."""
    total_req = sum(_status_codes.values())
    error_req = sum(v for k, v in _status_codes.items() if k.startswith("4") or k.startswith("5"))
    success_rate = round(((total_req - error_req) / total_req * 100.0) if total_req > 0 else 100.0, 1)
    error_rate = round((error_req / total_req * 100.0) if total_req > 0 else 0.0, 1)

    latencies = list(_recent_latencies)
    if latencies:
        avg_lat = round(float(np.mean(latencies)), 1)
        p95_lat = round(float(np.percentile(latencies, 95)), 1)
    else:
        avg_lat = 0.0
        p95_lat = 0.0

    # Helper for dependency stats
    def _calc_dep(key: str):
        st = _dependency_stats.get(key, {"total": 0, "errors": 0, "latencies": []})
        tot = st["total"]
        errs = st["errors"]
        l_list = list(st["latencies"])
        avg_ms = round(float(np.mean(l_list)), 1) if l_list else 0.0
        succ_rate = round(((tot - errs) / tot * 100.0) if tot > 0 else 100.0, 1)
        return tot, errs, avg_ms, succ_rate

    gem_tot, gem_err, gem_avg, gem_succ = _calc_dep("gemini")
    ocr_tot, ocr_err, ocr_avg, ocr_succ = _calc_dep("ocr")
    db_tot, db_err, db_avg, db_succ = _calc_dep("mongodb")
    tg_tot, tg_err, tg_avg, tg_succ = _calc_dep("telegram")

    return {
        "total_requests": total_req,
        "success_rate": success_rate,
        "error_rate": error_rate,
        "avg_latency_ms": avg_lat,
        "p95_latency_ms": p95_lat,
        "status_codes": dict(_status_codes),
        "route_counts": dict(_route_counts),
        "gemini_total": gem_tot,
        "gemini_errors": gem_err,
        "gemini_avg_ms": gem_avg,
        "gemini_success_rate": gem_succ,
        "ocr_total": ocr_tot,
        "ocr_errors": ocr_err,
        "ocr_avg_ms": ocr_avg,
        "ocr_success_rate": ocr_succ,
        "db_total": db_tot,
        "db_errors": db_err,
        "db_avg_ms": db_avg,
        "db_success_rate": db_succ,
        "telegram_total": tg_tot,
        "telegram_errors": tg_err,
        "telegram_avg_ms": tg_avg,
        "telegram_success_rate": tg_succ,
    }

