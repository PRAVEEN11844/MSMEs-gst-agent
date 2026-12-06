import time
import os
import contextlib
from typing import Dict, Any, Optional

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import Status, StatusCode
from opentelemetry.sdk.resources import Resource

from telemetry.metrics import record_dependency_call

# Setup global TracerProvider if not already configured
_provider = TracerProvider(
    resource=Resource.create({"service.name": "finsight-backend", "service.version": "2.0.0"})
)

# Use InMemory exporter for local retrieval, or console if in DEBUG
_in_memory_exporter = InMemorySpanExporter()
_provider.add_span_processor(SimpleSpanProcessor(_in_memory_exporter))

if os.getenv("OTEL_DEBUG_CONSOLE", "false").lower() == "true":
    _provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))

trace.set_tracer_provider(_provider)
_tracer = trace.get_tracer("finsight.telemetry", "2.0.0")


@contextlib.contextmanager
def trace_span(operation_name: str, attributes: Optional[Dict[str, Any]] = None, dependency_name: Optional[str] = None):
    """
    Context manager to trace an operation using OpenTelemetry.
    Captures duration, sets span status, and updates dependency metrics.
    Ensures telemetry failure cannot break business operations.
    """
    start_time = time.perf_counter()
    success = True
    error_type = None

    try:
        with _tracer.start_as_current_span(operation_name) as span:
            if attributes:
                for k, v in attributes.items():
                    if isinstance(v, (str, bool, int, float)):
                        span.set_attribute(k, v)
            try:
                yield span
                span.set_status(Status(StatusCode.OK))
            except Exception as e:
                success = False
                error_type = type(e).__name__
                span.set_status(Status(StatusCode.ERROR, str(e)))
                span.record_exception(e)
                raise
    except Exception:
        # Re-raise the application exception after span recorded it
        raise
    finally:
        duration_ms = (time.perf_counter() - start_time) * 1000.0
        if dependency_name:
            try:
                record_dependency_call(dependency_name, duration_ms, success, error_type)
            except Exception:
                pass


def trace_operation(operation_name: str, dependency_name: Optional[str] = None):
    """Decorator version of trace_span."""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            with trace_span(operation_name, dependency_name=dependency_name):
                return await func(*args, **kwargs)

        def sync_wrapper(*args, **kwargs):
            with trace_span(operation_name, dependency_name=dependency_name):
                return func(*args, **kwargs)

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    return decorator
