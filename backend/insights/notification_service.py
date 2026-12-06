"""
Smart Notification Service.
Manages in-app notifications and Telegram alerts with strict deduplication,
cooldown timers, and user notification preferences.
"""

from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import os
import asyncio
from bson import ObjectId
from database import notifications_collection, notification_prefs_collection


# 24-hour cooldown for identical alerts to avoid spamming
DEFAULT_COOLDOWN_HOURS = 24


def serialize_notification(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Serialize MongoDB notification doc."""
    d = dict(doc)
    if "_id" in d:
        d["id"] = str(d.pop("_id"))
    return d


def get_notifications(
    user_id: Optional[str] = None,
    unread_only: bool = False,
    limit: int = 50
) -> List[Dict[str, Any]]:
    """Retrieve notifications from MongoDB."""
    if notifications_collection is None:
        return []

    query: Dict[str, Any] = {}
    if user_id:
        query["user_id"] = user_id
    if unread_only:
        query["read"] = False

    try:
        docs = list(
            notifications_collection.find(query)
            .sort("created_at", -1)
            .limit(limit)
        )
        return [serialize_notification(d) for d in docs]
    except Exception as e:
        print(f"[Notifications] Error fetching: {e}")
        return []


def mark_notification_as_read(notification_id: str, user_id: Optional[str] = None) -> bool:
    """Mark single notification as read."""
    if notifications_collection is None:
        return False
    try:
        oid = ObjectId(notification_id)
    except Exception:
        return False

    q: Dict[str, Any] = {"_id": oid}
    if user_id:
        q["user_id"] = user_id

    res = notifications_collection.update_one(q, {"$set": {"read": True, "read_at": datetime.now().isoformat()}})
    return res.modified_count > 0


def mark_all_as_read(user_id: Optional[str] = None) -> int:
    """Mark all notifications for user as read."""
    if notifications_collection is None:
        return 0

    q: Dict[str, Any] = {"read": False}
    if user_id:
        q["user_id"] = user_id

    res = notifications_collection.update_many(q, {"$set": {"read": True, "read_at": datetime.now().isoformat()}})
    return res.modified_count


def get_user_preferences(user_id: Optional[str] = None) -> Dict[str, Any]:
    """Get notification preferences or default settings."""
    defaults = {
        "user_id": user_id,
        "in_app_enabled": True,
        "telegram_enabled": True,
        "telegram_chat_id": os.getenv("TELEGRAM_DEFAULT_CHAT_ID", ""),
        "min_severity": "info",  # info | warning | critical
        "alert_types": {
            "monthly_expenditure_increase": True,
            "budget_threshold_exceeded": True,
            "large_transaction_detected": True,
            "recurring_payment_increase": True,
            "cash_flow_deterioration": True,
            "duplicate_transaction": True,
            "gst_validation_warning": True,
            "monthly_summary_available": True,
        },
    }
    if notification_prefs_collection is None or not user_id:
        return defaults

    try:
        doc = notification_prefs_collection.find_one({"user_id": user_id})
        if doc:
            doc.pop("_id", None)
            defaults.update(doc)
    except Exception as e:
        print(f"[Notifications] Error fetching preferences: {e}")

    return defaults


def update_user_preferences(user_id: str, prefs: Dict[str, Any]) -> Dict[str, Any]:
    """Save user notification preferences."""
    current = get_user_preferences(user_id)
    current.update(prefs)
    current["user_id"] = user_id
    current["updated_at"] = datetime.now().isoformat()

    if notification_prefs_collection is not None:
        try:
            notification_prefs_collection.update_one(
                {"user_id": user_id},
                {"$set": current},
                upsert=True,
            )
        except Exception as e:
            print(f"[Notifications] Error saving preferences: {e}")

    return current


def dispatch_alerts_as_notifications(
    alerts: List[Dict[str, Any]],
    user_id: Optional[str] = None,
    telegram_bot = None,
) -> List[Dict[str, Any]]:
    """
    Convert new alerts to notifications with deduplication and cooldown.
    Optionally dispatch to Telegram if configured.
    """
    if not alerts or notifications_collection is None:
        return []

    prefs = get_user_preferences(user_id)
    created_notifications = []
    now = datetime.now()
    cooldown_cutoff = (now - timedelta(hours=DEFAULT_COOLDOWN_HOURS)).isoformat()

    for alert in alerts:
        rule_code = alert.get("rule_code", "GENERAL")
        rel_alert_id = alert.get("alert_id")

        # 1. Cooldown & Deduplication check:
        # Check if an active notification for this exact alert_id or (rule_code + category/merchant) was created recently
        dedup_query: Dict[str, Any] = {
            "created_at": {"$gte": cooldown_cutoff},
            "$or": [
                {"related_alert_id": rel_alert_id},
                {"rule_code": rule_code, "affected_category": alert.get("affected_category")},
            ],
        }
        if user_id:
            dedup_query["user_id"] = user_id

        existing = notifications_collection.find_one(dedup_query)
        if existing:
            # Skip: condition unchanged within cooldown window
            continue

        notif_doc = {
            "user_id": user_id,
            "title": alert.get("title", "Financial Alert"),
            "description": alert.get("description", ""),
            "notification_type": _map_rule_to_type(rule_code),
            "rule_code": rule_code,
            "severity": alert.get("severity", "info"),
            "related_alert_id": rel_alert_id,
            "affected_category": alert.get("affected_category"),
            "affected_merchant": alert.get("affected_merchant"),
            "detected_amount": alert.get("detected_amount"),
            "suggested_action": alert.get("suggested_action"),
            "read": False,
            "created_at": now.isoformat(),
            "delivery_status": {
                "in_app": "delivered" if prefs.get("in_app_enabled") else "disabled",
                "telegram": "pending",
            },
        }

        # Insert to DB
        res = notifications_collection.insert_one(notif_doc)
        notif_doc["id"] = str(res.inserted_id)
        notif_doc.pop("_id", None)
        created_notifications.append(notif_doc)

        # Dispatch to Telegram if enabled
        if prefs.get("telegram_enabled") and telegram_bot and prefs.get("telegram_chat_id"):
            _try_send_telegram_notification(
                telegram_bot=telegram_bot,
                chat_id=prefs["telegram_chat_id"],
                notif=notif_doc,
            )

    return created_notifications


def _map_rule_to_type(rule_code: str) -> str:
    if "BUDGET" in rule_code:
        return "budget_threshold_exceeded"
    if "LARGE_TX" in rule_code:
        return "large_transaction_detected"
    if "DUPLICATE" in rule_code:
        return "duplicate_transaction"
    if "RECURRING" in rule_code:
        return "recurring_payment_increase"
    if "CATEGORY_SPIKE" in rule_code or "MOM" in rule_code:
        return "monthly_expenditure_increase"
    if "GST" in rule_code:
        return "gst_validation_warning"
    return "general_financial_alert"


def _try_send_telegram_notification(telegram_bot, chat_id: str, notif: Dict[str, Any]):
    """Send alert to Telegram without blocking or raising exceptions."""
    try:
        sev_emoji = "🚨" if notif["severity"] == "critical" else ("⚠️" if notif["severity"] == "warning" else "ℹ️")
        text = (
            f"{sev_emoji} *FinSight Alert: {notif['title']}*\n\n"
            f"{notif['description']}\n\n"
            f"💡 *Action:* {notif.get('suggested_action', 'Review in dashboard.')}"
        )
        if asyncio.iscoroutinefunction(getattr(telegram_bot, "send_message", None)):
            asyncio.create_task(telegram_bot.send_message(chat_id=chat_id, text=text, parse_mode="Markdown"))
    except Exception as e:
        print(f"[Telegram Notification] Non-fatal delivery failure: {e}")

