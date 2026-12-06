from datetime import datetime, timedelta, timezone
import logging

logger = logging.getLogger("telemetry.retention")

def setup_retention_policy(retention_days: int = 90):
    """
    Ensures MongoDB TTL index exists on telemetry_events collection
    to automatically expire raw events older than retention_days.
    """
    try:
        from database import telemetry_events_collection
        if telemetry_events_collection is not None:
            # 90 days in seconds = 90 * 86400 = 7,776,000
            expire_seconds = retention_days * 86400
            telemetry_events_collection.create_index(
                "timestamp",
                expireAfterSeconds=expire_seconds,
                name="telemetry_ttl_index",
                background=True
            )
            logger.info(f"[Telemetry Retention] TTL index configured for {retention_days} days retention.")
    except Exception as e:
        logger.warning(f"[Telemetry Retention] Failed to create TTL index: {e}")


def purge_old_events(retention_days: int = 90) -> int:
    """
    Manual purge utility to delete events older than retention_days.
    """
    try:
        from database import telemetry_events_collection
        if telemetry_events_collection is not None:
            cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)
            res = telemetry_events_collection.delete_many({"timestamp": {"$lt": cutoff}})
            return res.deleted_count
    except Exception as e:
        logger.warning(f"[Telemetry Retention] Manual purge error: {e}")
    return 0

