import re
import hashlib
from typing import Dict, Any, Optional

# Documented Allowlisted Event Catalogue
ALLOWLISTED_EVENTS = {
    # Product & User Behavior Events
    "page_viewed",
    "document_upload_started",
    "document_upload_completed",
    "document_upload_failed",
    "ai_chat_message_sent",
    "ai_chat_response_received",
    "ai_chat_request_failed",
    "gst_invoice_uploaded",
    "gst_extraction_failed",
    "insights_viewed",
    "budget_created",
    "budget_updated",
    "budget_deleted",
    "alert_viewed",
    "notification_opened",
    "report_exported",
    "reminder_created",
    
    # Technical & System Observability Events
    "api_request_completed",
    "api_request_failed",
    "dependency_latency",
    "frontend_error",
    "backend_exception",
}

# Forbidden keys in telemetry properties
FORBIDDEN_PROPERTY_KEYS = {
    "password",
    "token",
    "access_token",
    "id_token",
    "auth",
    "authorization",
    "pan",
    "gstin",
    "amount",
    "total_amount",
    "merchant",
    "vendor",
    "invoice",
    "invoice_number",
    "prompt",
    "message",
    "chat_message",
    "email",
    "phone",
    "account",
    "account_number",
    "bank_account",
    "credit_card",
    "aadhaar",
    "raw_text",
    "image",
    "file_content",
    "secret",
    "key",
    "api_key",
    "connection_string",
    "mongo_uri",
}

# Regex for sensitive patterns (PAN, GSTIN, JWT tokens, email)
PAN_REGEX = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]{1}\b", re.IGNORECASE)
GSTIN_REGEX = re.compile(r"\b[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}\b", re.IGNORECASE)
EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
JWT_REGEX = re.compile(r"eyJ[a-zA-Z0-9_-]{4,}\.[a-zA-Z0-9_-]{4,}\.[a-zA-Z0-9_.-]*")

SALT = "finsight-telemetry-salt-2026"


def hash_identifier(raw_id: Optional[str]) -> Optional[str]:
    """Produces a deterministic pseudonymous SHA-256 hash of an identifier."""
    if not raw_id:
        return None
    raw_str = str(raw_id).strip()
    if not raw_str:
        return None
    return hashlib.sha256(f"{SALT}:{raw_str}".encode("utf-8")).hexdigest()[:24]


def is_allowed_event(event_name: str) -> bool:
    """Verifies that the event is within the allowlisted catalogue."""
    return bool(event_name and event_name.strip() in ALLOWLISTED_EVENTS)


def scrub_string(value: str) -> str:
    """Scrubs any embedded PAN, GSTIN, Email or JWT from text strings."""
    if not isinstance(value, str):
        return value
    val = PAN_REGEX.sub("[REDACTED_PAN]", value)
    val = GSTIN_REGEX.sub("[REDACTED_GSTIN]", val)
    val = EMAIL_REGEX.sub("[REDACTED_EMAIL]", val)
    val = JWT_REGEX.sub("[REDACTED_TOKEN]", val)
    return val


def sanitize_properties(props: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Sanitizes event properties:
    - Removes forbidden keys.
    - Limits string lengths.
    - Scrubs sensitive patterns from strings.
    - Rejects nested structures exceeding depth 3 or size 20 keys.
    """
    if not props or not isinstance(props, dict):
        return {}

    sanitized: Dict[str, Any] = {}
    for key, val in list(props.items())[:20]:
        k_lower = str(key).strip().lower()
        
        # Check against forbidden keywords
        if any(bad in k_lower for bad in FORBIDDEN_PROPERTY_KEYS):
            continue

        if isinstance(val, (int, float, bool)):
            sanitized[key] = val
        elif isinstance(val, str):
            # Limit length and scrub
            clean_str = scrub_string(val[:200])
            sanitized[key] = clean_str
        elif isinstance(val, dict):
            # Shallow recursive sanitization
            sub_dict = {}
            for sub_k, sub_v in list(val.items())[:10]:
                sub_k_lower = str(sub_k).strip().lower()
                if not any(bad in sub_k_lower for bad in FORBIDDEN_PROPERTY_KEYS):
                    if isinstance(sub_v, (int, float, bool)):
                        sub_dict[sub_k] = sub_v
                    elif isinstance(sub_v, str):
                        sub_dict[sub_k] = scrub_string(sub_v[:200])
            sanitized[key] = sub_dict
        elif isinstance(val, list):
            clean_list = []
            for item in val[:10]:
                if isinstance(item, (int, float, bool)):
                    clean_list.append(item)
                elif isinstance(item, str):
                    clean_list.append(scrub_string(item[:100]))
            sanitized[key] = clean_list

    return sanitized
