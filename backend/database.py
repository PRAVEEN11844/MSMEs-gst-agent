from pymongo import MongoClient
from pymongo.errors import OperationFailure, ConnectionFailure
import os
import certifi
from dotenv import load_dotenv

import pathlib as _pathlib
load_dotenv(next(
    (p for p in [
        _pathlib.Path(__file__).parent / ".env",
        _pathlib.Path(__file__).parent.parent / ".env",
    ] if p.exists()),
    None
))


MONGO_URI = os.getenv("MONGO_URI") or os.getenv("MONGODB_URI")
DB_NAME = os.getenv("DB_NAME") or os.getenv("DATABASE_NAME") or "ragmodel1"

# Connect with explicit timeouts and proper SSL certificates
try:
    client = MongoClient(
        MONGO_URI,
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=5000,
        socketTimeoutMS=5000,
        tls=True,
        tlsCAFile=certifi.where(),
    )
except Exception as e:
    print(f"[MongoDB] WARNING: Could not create MongoClient: {e}")
    client = None

db = None
transactions_collection = None
reminders_collection = None
gst_invoices_collection = None
budgets_collection = None
alerts_collection = None
notifications_collection = None
notification_prefs_collection = None
telemetry_events_collection = None

if client is not None:
    # Test connection
    try:
        client.admin.command("ping")
        print(f"[MongoDB] Successfully connected to Atlas cluster!")
    except Exception as e:
        print(f"[MongoDB] WARNING: Could not connect to MongoDB Atlas: {e}")
        print("[MongoDB] The app will start but DB operations may fail.")

    db = client[DB_NAME]
    transactions_collection = db["transactions"]
    reminders_collection = db["reminders"]
    gst_invoices_collection = db["gst_invoices"]
    budgets_collection = db["budgets"]
    alerts_collection = db["financial_alerts"]
    notifications_collection = db["notifications"]
    notification_prefs_collection = db["notification_preferences"]
    telemetry_events_collection = db["telemetry_events"]

    # Create indexes (non-fatal if they fail)
    try:
        try:
            transactions_collection.drop_index("tx_dedup_index")
        except OperationFailure:
            pass

        transactions_collection.create_index(
            [("merchant", 1), ("amount", 1), ("date", 1)],
            unique=True,
            name="tx_dedup_index"
        )
        reminders_collection.create_index("merchant", name="reminder_merchant_index")
        
        # GST Invoice Unique Index
        try:
            gst_invoices_collection.drop_index("gst_invoice_dedup_index")
        except OperationFailure:
            pass
            
        gst_invoices_collection.create_index(
            "invoice_number",
            unique=True,
            name="gst_invoice_dedup_index"
        )

        # Insights & Budget Indexes
        budgets_collection.create_index([("user_id", 1), ("month", 1), ("category", 1)], name="budget_user_month_cat_idx")
        alerts_collection.create_index([("user_id", 1), ("created_at", -1)], name="alerts_user_time_idx")
        alerts_collection.create_index([("rule_code", 1), ("affected_category", 1), ("detection_date", 1)], name="alerts_dedup_idx")
        notifications_collection.create_index([("user_id", 1), ("read", 1), ("created_at", -1)], name="notif_user_read_idx")
        notification_prefs_collection.create_index("user_id", unique=True, sparse=True, name="notif_pref_user_idx")
        
        # Telemetry Indexes (Observability & TTL Retention)
        telemetry_events_collection.create_index([("timestamp", -1)], name="telemetry_time_idx")
        telemetry_events_collection.create_index([("event_name", 1), ("timestamp", -1)], name="telemetry_name_time_idx")
        telemetry_events_collection.create_index([("category", 1), ("timestamp", -1)], name="telemetry_cat_time_idx")
        telemetry_events_collection.create_index("anonymous_id", sparse=True, name="telemetry_anon_idx")
        # Automatic TTL retention (90 days = 7,776,000s)
        telemetry_events_collection.create_index("timestamp", expireAfterSeconds=7776000, name="telemetry_ttl_idx")

        print(f"[MongoDB] Connected to database: {DB_NAME}")
        print(f"[MongoDB] Collections: transactions, reminders, gst_invoices, budgets, financial_alerts, notifications, notification_preferences, telemetry_events")
    except Exception as e:
        print(f"[MongoDB] WARNING: Could not create indexes: {e}")
        print("[MongoDB] The app will start but some DB features may not work.")
else:
    print("[MongoDB] No client available. The app will start without database support.")
