"""
FastAPI Routes for FinSight Smart Financial Insights & Alerts.
Implements:
- Monthly expenditure analysis
- Month-over-month comparison
- Category trends & breakdowns
- Deviation alerts & financial health scoring
- User-defined budget CRUD
- Notification management & preferences
- Monthly executive reports
"""

from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

from auth_deps import get_optional_uid
from database import transactions_collection, gst_invoices_collection, reminders_collection

from insights.expenditure_analyzer import analyze_monthly_expenditure
from insights.comparison_engine import compare_monthly_periods
from insights.anomaly_detector import detect_spending_anomalies
from insights.financial_rules import evaluate_financial_rules
from insights.budget_service import (
    get_all_budgets,
    create_budget,
    update_budget,
    delete_budget,
    calculate_budget_utilization,
)
from insights.notification_service import (
    get_notifications,
    mark_notification_as_read,
    mark_all_as_read,
    get_user_preferences,
    update_user_preferences,
    dispatch_alerts_as_notifications,
)
from insights.report_generator import generate_monthly_financial_report

router = APIRouter()


# -------------------------------------------------------------
# Pydantic Request Models
# -------------------------------------------------------------

class BudgetCreateRequest(BaseModel):
    category: str = Field(..., description="Category name (e.g. Shopping, Utilities)")
    monthly_limit: float = Field(..., gt=0, description="Monthly spending ceiling")
    month: Optional[str] = Field(None, description="Target month in YYYY-MM or 'all'")
    alert_thresholds: Optional[List[int]] = Field(default=[70, 90, 100])
    notes: Optional[str] = Field(None)


class BudgetUpdateRequest(BaseModel):
    category: Optional[str] = None
    monthly_limit: Optional[float] = Field(None, gt=0)
    month: Optional[str] = None
    alert_thresholds: Optional[List[int]] = None
    notes: Optional[str] = None


class PreferencesUpdateRequest(BaseModel):
    in_app_enabled: Optional[bool] = None
    telegram_enabled: Optional[bool] = None
    telegram_chat_id: Optional[str] = None
    min_severity: Optional[str] = None
    alert_types: Optional[Dict[str, bool]] = None


# -------------------------------------------------------------
# Data Loader Helpers
# -------------------------------------------------------------

def _load_stored_transactions() -> List[Dict[str, Any]]:
    if transactions_collection is None:
        return []
    try:
        return list(transactions_collection.find({}, {"_id": 0}))
    except Exception as e:
        print(f"[Insights] Failed loading transactions: {e}")
        return []


def _load_stored_gst_invoices() -> List[Dict[str, Any]]:
    if gst_invoices_collection is None:
        return []
    try:
        return list(gst_invoices_collection.find({}, {"_id": 0}))
    except Exception as e:
        print(f"[Insights] Failed loading GST invoices: {e}")
        return []


def _load_stored_reminders() -> List[Dict[str, Any]]:
    if reminders_collection is None:
        return []
    try:
        return list(reminders_collection.find({}, {"_id": 0}))
    except Exception as e:
        print(f"[Insights] Failed loading reminders: {e}")
        return []


# -------------------------------------------------------------
# 1. Monthly Expenditure Analysis
# -------------------------------------------------------------

@router.get("/insights/monthly")
async def get_monthly_expenditure_endpoint(
    month: Optional[str] = Query(None, description="Month format YYYY-MM"),
    uid: Optional[str] = Depends(get_optional_uid),
):
    """Retrieve monthly expenditure, category percentages, and day-by-day stats."""
    try:
        txns = _load_stored_transactions()
        result = analyze_monthly_expenditure(txns, selected_month=month)
        return JSONResponse(content={"success": True, "data": result, "error": None})
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})


# -------------------------------------------------------------
# 2. Month-over-Month Comparison
# -------------------------------------------------------------

@router.get("/insights/comparison")
async def get_comparison_endpoint(
    month: Optional[str] = Query(None, description="Target month in YYYY-MM"),
    uid: Optional[str] = Depends(get_optional_uid),
):
    """Compare target month vs previous month, same month last year, and 3-month rolling average."""
    try:
        txns = _load_stored_transactions()
        result = compare_monthly_periods(txns, target_month=month)
        return JSONResponse(content={"success": True, "data": result, "error": None})
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})


# -------------------------------------------------------------
# 3. Category Trends & Distribution
# -------------------------------------------------------------

@router.get("/insights/categories")
async def get_category_insights_endpoint(
    month: Optional[str] = Query(None),
    uid: Optional[str] = Depends(get_optional_uid),
):
    """Retrieve category-wise spending distribution and multi-month breakdown."""
    try:
        txns = _load_stored_transactions()
        res = analyze_monthly_expenditure(txns, selected_month=month)
        current = res["current"]
        return JSONResponse(content={
            "success": True,
            "data": {
                "month": current["month"],
                "month_label": current["month_label"],
                "total_expenditure": current["total_expenditure"],
                "categories": current["top_categories"],
                "category_percentages": current["category_percentages"],
            },
            "error": None
        })
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})


# -------------------------------------------------------------
# 4. Spending Alerts & Anomalies
# -------------------------------------------------------------

@router.get("/insights/alerts")
async def get_spending_alerts_endpoint(
    uid: Optional[str] = Depends(get_optional_uid),
):
    """Retrieve active spending deviation alerts with suggested actions."""
    try:
        txns = _load_stored_transactions()
        budgets = get_all_budgets(user_id=uid)
        gst = _load_stored_gst_invoices()
        reminders = _load_stored_reminders()

        alerts = detect_spending_anomalies(
            transactions=txns,
            budgets=budgets,
            gst_invoices=gst,
            recurring_payments=reminders,
        )

        # Dispatch alerts as notifications (with cooldown deduplication)
        from main import telegram_app
        bot_instance = getattr(telegram_app, "bot", None) if telegram_app else None
        dispatch_alerts_as_notifications(alerts, user_id=uid, telegram_bot=bot_instance)

        return JSONResponse(content={"success": True, "data": {"alerts": alerts, "count": len(alerts)}, "error": None})
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})


# -------------------------------------------------------------
# 5. Executive Insights Summary
# -------------------------------------------------------------

@router.get("/insights/summary")
async def get_insights_summary_endpoint(
    uid: Optional[str] = Depends(get_optional_uid),
):
    """Combined dashboard summary: KPIs, Financial Health Score, MoM snapshot, active alerts."""
    try:
        txns = _load_stored_transactions()
        gst = _load_stored_gst_invoices()
        budgets = get_all_budgets(user_id=uid)

        # 1. Base expenditure
        exp_data = analyze_monthly_expenditure(txns)
        current = exp_data["current"]

        # 2. Alerts
        alerts = detect_spending_anomalies(
            transactions=txns,
            budgets=budgets,
            gst_invoices=gst,
        )

        # 3. Financial Rules & Health Score
        rules_eval = evaluate_financial_rules(
            transactions=txns,
            gst_invoices=gst,
            budgets=budgets,
        )

        # 4. Budget utilization
        budget_summary = calculate_budget_utilization(txns, user_id=uid, month=current["month"])

        # 5. Unread notifications count
        notifs = get_notifications(user_id=uid, unread_only=True)

        return JSONResponse(content={
            "success": True,
            "data": {
                "current_month": current["month"],
                "current_month_label": current["month_label"],
                "total_expenditure": current["total_expenditure"],
                "total_income": current["total_income"],
                "net_cash_flow": current["net_cash_flow"],
                "average_daily_expenditure": current["average_daily_expenditure"],
                "transaction_count": current["transaction_count"],
                "health_score": rules_eval["health_score"],
                "health_rating": rules_eval["score_rating"],
                "health_reasons": rules_eval["score_reasons"],
                "mom_comparison": exp_data.get("comparison"),
                "top_categories": current["top_categories"][:4],
                "active_alerts_count": len(alerts),
                "unread_notifications_count": len(notifs),
                "budget_utilization": {
                    "total_budgeted": budget_summary["total_budgeted"],
                    "total_spent": budget_summary["total_spent"],
                    "percentage": budget_summary["overall_utilization_percentage"],
                    "exceeded_count": budget_summary["exceeded_count"],
                },
                "monthly_trend": exp_data.get("monthly_trend", []),
            },
            "error": None
        })
    except Exception as e:
        import traceback; traceback.print_exc()
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})


# -------------------------------------------------------------
# 6. Budget CRUD Endpoints
# -------------------------------------------------------------

@router.get("/budgets")
async def list_budgets_endpoint(
    month: Optional[str] = Query(None),
    uid: Optional[str] = Depends(get_optional_uid),
):
    """List all category budgets and their utilization metrics."""
    try:
        txns = _load_stored_transactions()
        result = calculate_budget_utilization(txns, user_id=uid, month=month)
        return JSONResponse(content={"success": True, "data": result, "error": None})
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})


@router.post("/budgets")
async def create_budget_endpoint(
    req: BudgetCreateRequest,
    uid: Optional[str] = Depends(get_optional_uid),
):
    """Create or update a category budget."""
    try:
        res = create_budget(req.dict(), user_id=uid)
        return JSONResponse(content={"success": True, "data": res, "error": None})
    except ValueError as ve:
        return JSONResponse(status_code=400, content={"success": False, "data": None, "error": str(ve)})
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})


@router.patch("/budgets/{budget_id}")
async def update_budget_endpoint(
    budget_id: str,
    req: BudgetUpdateRequest,
    uid: Optional[str] = Depends(get_optional_uid),
):
    """Update an existing category budget."""
    try:
        updated = update_budget(budget_id, req.dict(exclude_unset=True), user_id=uid)
        if not updated:
            return JSONResponse(status_code=404, content={"success": False, "data": None, "error": "Budget not found"})
        return JSONResponse(content={"success": True, "data": updated, "error": None})
    except ValueError as ve:
        return JSONResponse(status_code=400, content={"success": False, "data": None, "error": str(ve)})
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})


@router.delete("/budgets/{budget_id}")
async def delete_budget_endpoint(
    budget_id: str,
    uid: Optional[str] = Depends(get_optional_uid),
):
    """Delete a category budget."""
    try:
        ok = delete_budget(budget_id, user_id=uid)
        if not ok:
            return JSONResponse(status_code=404, content={"success": False, "data": None, "error": "Budget not found or already deleted"})
        return JSONResponse(content={"success": True, "data": {"deleted": True}, "error": None})
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})


# -------------------------------------------------------------
# 7. Notifications Endpoints
# -------------------------------------------------------------

@router.get("/notifications")
async def list_notifications_endpoint(
    unread_only: bool = Query(False),
    limit: int = Query(50),
    uid: Optional[str] = Depends(get_optional_uid),
):
    """List user in-app notifications."""
    try:
        notifs = get_notifications(user_id=uid, unread_only=unread_only, limit=limit)
        return JSONResponse(content={"success": True, "data": {"notifications": notifs, "count": len(notifs)}, "error": None})
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})


@router.patch("/notifications/{notification_id}/read")
async def mark_read_endpoint(
    notification_id: str,
    uid: Optional[str] = Depends(get_optional_uid),
):
    """Mark a notification as read."""
    try:
        ok = mark_notification_as_read(notification_id, user_id=uid)
        if not ok:
            return JSONResponse(status_code=404, content={"success": False, "data": None, "error": "Notification not found"})
        return JSONResponse(content={"success": True, "data": {"read": True}, "error": None})
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})


@router.post("/notifications/read-all")
async def mark_all_read_endpoint(
    uid: Optional[str] = Depends(get_optional_uid),
):
    """Mark all notifications as read."""
    try:
        count = mark_all_as_read(user_id=uid)
        return JSONResponse(content={"success": True, "data": {"marked_count": count}, "error": None})
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})


@router.get("/notifications/preferences")
async def get_preferences_endpoint(
    uid: Optional[str] = Depends(get_optional_uid),
):
    """Get notification preferences."""
    try:
        prefs = get_user_preferences(user_id=uid)
        return JSONResponse(content={"success": True, "data": prefs, "error": None})
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})


@router.put("/notifications/preferences")
async def update_preferences_endpoint(
    req: PreferencesUpdateRequest,
    uid: Optional[str] = Depends(get_optional_uid),
):
    """Update notification preferences."""
    try:
        updated = update_user_preferences(user_id=uid or "anonymous", prefs=req.dict(exclude_unset=True))
        return JSONResponse(content={"success": True, "data": updated, "error": None})
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})


# -------------------------------------------------------------
# 8. Monthly Financial Health Report
# -------------------------------------------------------------

@router.get("/reports/monthly")
async def get_monthly_report_endpoint(
    month: Optional[str] = Query(None, description="Month in YYYY-MM"),
    ai_synthesis: bool = Query(True, description="Enable Gemini summary synthesis"),
    uid: Optional[str] = Depends(get_optional_uid),
):
    """Generate or retrieve the comprehensive monthly financial health report."""
    try:
        txns = _load_stored_transactions()
        gst = _load_stored_gst_invoices()
        budgets = get_all_budgets(user_id=uid)
        reminders = _load_stored_reminders()

        report = generate_monthly_financial_report(
            transactions=txns,
            month=month,
            gst_invoices=gst,
            budgets=budgets,
            recurring_payments=reminders,
            use_ai_synthesis=ai_synthesis,
        )
        return JSONResponse(content={"success": True, "data": report, "error": None})
    except Exception as e:
        import traceback; traceback.print_exc()
        return JSONResponse(status_code=500, content={"success": False, "data": None, "error": str(e)})

