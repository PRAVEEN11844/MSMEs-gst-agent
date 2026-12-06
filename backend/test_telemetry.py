import unittest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone
from fastapi.testclient import TestClient

from main import app
from telemetry.sanitization import (
    is_allowed_event,
    sanitize_properties,
    hash_identifier,
    scrub_string,
    ALLOWLISTED_EVENTS,
    FORBIDDEN_PROPERTY_KEYS,
)
from telemetry.schemas import TelemetryEventInput, TelemetryBatchInput
from telemetry.event_service import (
    record_event,
    record_batch,
    get_admin_overview,
    get_admin_usage,
    get_admin_system_health,
    get_admin_errors,
    _in_memory_event_buffer,
)
from telemetry.metrics import (
    record_http_request,
    record_dependency_call,
    get_metrics_snapshot,
)
from telemetry.retention import purge_old_events

class TestFinSightTelemetry(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)
        _in_memory_event_buffer.clear()

    # 1. Event Allowlisting
    def test_01_event_allowlisting(self):
        self.assertTrue(is_allowed_event("page_viewed"))
        self.assertTrue(is_allowed_event("document_upload_started"))
        self.assertTrue(is_allowed_event("ai_chat_message_sent"))
        self.assertTrue(is_allowed_event("gst_invoice_uploaded"))
        self.assertTrue(is_allowed_event("insights_viewed"))
        self.assertTrue(is_allowed_event("api_request_completed"))
        
        # Arbitrary / untracked events must be rejected
        self.assertFalse(is_allowed_event("user_clicked_random_button"))
        self.assertFalse(is_allowed_event("hacked_event_injection"))
        self.assertFalse(is_allowed_event(""))

    # 2. Forbidden Properties & PII Scrubbing
    def test_02_sensitive_data_scrubbing(self):
        props = {
            "page": "/dashboard",
            "password": "secret_password_123",  # Forbidden
            "pan": "ABCDE1234F",               # Forbidden
            "gstin": "27ABCDE1234F1Z5",        # Forbidden
            "amount": 5420.50,                 # Forbidden
            "merchant": "Vendor XYZ",          # Forbidden
            "message": "User chat text here",  # Forbidden
            "duration_ms": 142.5,              # Allowed
            "status": "success",               # Allowed
            "raw_notes": "Client email is test@domain.com and token is eyJhbGciOi.eyJzdWIi.abcdef",
        }
        sanitized = sanitize_properties(props)

        # Forbidden keys removed
        for forbidden in ["password", "pan", "gstin", "amount", "merchant", "message"]:
            self.assertNotIn(forbidden, sanitized)

        # Allowed keys preserved
        self.assertEqual(sanitized["page"], "/dashboard")
        self.assertEqual(sanitized["status"], "success")
        self.assertEqual(sanitized["duration_ms"], 142.5)

        # Embedded PII in string scrubbed
        self.assertIn("[REDACTED_EMAIL]", sanitized["raw_notes"])
        self.assertIn("[REDACTED_TOKEN]", sanitized["raw_notes"])
        self.assertNotIn("test@domain.com", sanitized["raw_notes"])

    # 3. User Pseudonymization
    def test_03_user_pseudonymization(self):
        raw_uid = "firebase_user_abc_123"
        hash1 = hash_identifier(raw_uid)
        hash2 = hash_identifier(raw_uid)
        
        # Deterministic but non-reversible
        self.assertEqual(hash1, hash2)
        self.assertNotIn(raw_uid, hash1)
        self.assertEqual(len(hash1), 24)
        self.assertIsNone(hash_identifier(None))
        self.assertIsNone(hash_identifier(""))

    # 4. Schema Validation (Rejects Invalid Events)
    def test_04_schema_validation(self):
        # Valid event
        ev = TelemetryEventInput(
            event_name="page_viewed",
            session_id="sess_12345",
            properties={"page": "/insights"}
        )
        self.assertEqual(ev.event_name, "page_viewed")

        # Invalid event name raises ValueError
        with self.assertRaises(ValueError):
            TelemetryEventInput(
                event_name="unallowed_arbitrary_event",
                session_id="sess_12345",
            )

    # 5. Ingestion API Endpoint
    def test_05_ingest_telemetry_endpoint(self):
        payload = {
            "event_name": "page_viewed",
            "category": "user_behavior",
            "session_id": "sess_unit_test",
            "properties": {"page": "/dashboard", "status": "ok"}
        }
        res = self.client.post("/api/telemetry/events", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["count"], 1)

    # 6. Batch Ingestion API Endpoint
    def test_06_batch_ingest_endpoint(self):
        batch_payload = {
            "events": [
                {
                    "event_name": "document_upload_started",
                    "category": "workflow",
                    "session_id": "sess_batch_1",
                    "properties": {"file_type": "image/png"}
                },
                {
                    "event_name": "document_upload_completed",
                    "category": "workflow",
                    "session_id": "sess_batch_1",
                    "properties": {"duration_ms": 320}
                }
            ]
        }
        res = self.client.post("/api/telemetry/events", json=batch_payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["count"], 2)

    # 7. Telemetry Failure Isolation (MongoDB Outage Tolerance)
    def test_07_telemetry_failure_isolation(self):
        ev = TelemetryEventInput(
            event_name="alert_viewed",
            session_id="sess_mock_fail",
            properties={"alert_type": "SPEND_SPIKE"}
        )
        # Mock database failure
        with patch("telemetry.event_service._get_collection") as mock_col:
            mock_col.return_value.insert_one.side_effect = Exception("DB Connection Timeout")
            # Must not raise exception!
            result = record_event(ev)
            # Safe memory fallback must capture the event
            self.assertIn("alert_viewed", [d["event_name"] for d in _in_memory_event_buffer])

    # 8. Admin Authentication Protection
    def test_08_admin_auth_protection(self):
        # 1. Unauthenticated request to admin route -> 401
        res = self.client.get("/api/admin/telemetry/overview")
        self.assertEqual(res.status_code, 401)

        # 2. Authenticated via valid X-Admin-Key -> 200
        res_admin = self.client.get(
            "/api/admin/telemetry/overview",
            headers={"X-Admin-Key": "finsight-telemetry-admin-secret-2026"}
        )
        self.assertEqual(res_admin.status_code, 200)
        data = res_admin.json()
        self.assertIn("kpis", data)
        self.assertIn("top_pages", data)

    # 9. Admin Usage & Health Endpoints
    def test_09_admin_usage_and_health(self):
        headers = {"X-Admin-Key": "finsight-telemetry-admin-secret-2026"}
        
        # Usage endpoint
        res_usage = self.client.get("/api/admin/telemetry/usage", headers=headers)
        self.assertEqual(res_usage.status_code, 200)
        usage_data = res_usage.json()
        self.assertIn("daily_active_users_trend", usage_data)
        self.assertIn("feature_adoption", usage_data)

        # Health endpoint
        res_health = self.client.get("/api/admin/telemetry/health", headers=headers)
        self.assertEqual(res_health.status_code, 200)
        health_data = res_health.json()
        self.assertIn("dependencies", health_data)
        self.assertIn("status_code_distribution", health_data)

    # 10. Admin Errors Endpoint
    def test_10_admin_errors_endpoint(self):
        headers = {"X-Admin-Key": "finsight-telemetry-admin-secret-2026"}
        res_errors = self.client.get("/api/admin/telemetry/errors", headers=headers)
        self.assertEqual(res_errors.status_code, 200)
        errors_data = res_errors.json()
        self.assertIn("backend_errors", errors_data)
        self.assertIn("frontend_errors", errors_data)

    # 11. Technical Latency & Dependency Metrics
    def test_11_metrics_and_latency_recording(self):
        record_http_request("GET", "/api/transactions", 200, 45.2)
        record_http_request("POST", "/api/analyze", 500, 1200.0)
        record_dependency_call("gemini", 850.0, True)
        record_dependency_call("gemini", 1100.0, False, "ResourceExhausted")
        record_dependency_call("ocr", 320.0, True)

        snapshot = get_metrics_snapshot()
        self.assertGreaterEqual(snapshot["total_requests"], 2)
        self.assertEqual(snapshot["gemini_total"], 2)
        self.assertEqual(snapshot["gemini_errors"], 1)
        self.assertEqual(snapshot["ocr_total"], 1)
        self.assertEqual(snapshot["ocr_errors"], 0)

    # 12. Retention Purge Behavior
    def test_12_retention_purge(self):
        with patch("database.telemetry_events_collection") as mock_col:
            mock_col.delete_many.return_value.deleted_count = 15
            deleted = purge_old_events(retention_days=90)
            self.assertEqual(deleted, 15)

    # 13. Upload Completion Rate Default
    def test_13_upload_completion_rate_zero_when_no_data(self):
        # When no upload events have been recorded, upload_completion_rate must be 0.0, not 100.0
        with patch("telemetry.event_service._get_collection") as mock_col:
            mock_col.return_value = None
            _in_memory_event_buffer.clear()
            overview = get_admin_overview(days=30)
            self.assertEqual(overview.kpis.upload_completion_rate, 0.0)

    # 14. Document Upload Workflow Conversion Tracking
    def test_14_document_upload_tracking_and_conversion(self):
        record_event(TelemetryEventInput(
            event_name="document_upload_started",
            category="workflow",
            session_id="sess_up_1",
            properties={"file_type": "image/png"}
        ))
        record_event(TelemetryEventInput(
            event_name="document_upload_completed",
            category="workflow",
            session_id="sess_up_1",
            properties={"ocr_confidence": 0.95}
        ))
        overview = get_admin_overview(days=30)
        self.assertGreater(overview.kpis.upload_completion_rate, 0.0)

        usage = get_admin_usage(days=30)
        self.assertIn("Document Upload", usage.feature_adoption)
        self.assertGreaterEqual(usage.feature_adoption["Document Upload"], 2)


if __name__ == "__main__":
    unittest.main()
