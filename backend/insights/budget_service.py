"""
Budget Management and Tracking Service.
Allows creating, updating, deleting category budgets,
and computes real-time expenditure against configured thresholds.
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
from bson import ObjectId
from database import budgets_collection
from .expenditure_analyzer import safe_parse_amount, safe_parse_date, classify_transaction_type


def serialize_budget(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Serialize MongoDB budget doc."""
    d = dict(doc)
    if "_id" in d:
        d["id"] = str(d.pop("_id"))
    return d


def get_all_budgets(user_id: Optional[str] = None, month: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieve budgets from MongoDB."""
    if budgets_collection is None:
        return []

    query: Dict[str, Any] = {}
    if user_id:
        query["user_id"] = user_id
    if month:
        # Match either month-specific or global "all"
        query["$or"] = [{"month": month}, {"month": "all"}, {"month": {"$exists": False}}]

    try:
        docs = list(budgets_collection.find(query))
        return [serialize_budget(d) for d in docs]
    except Exception as e:
        print(f"[Budgets] Error fetching budgets: {e}")
        return []


def create_budget(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    """Create a new category budget."""
    if budgets_collection is None:
        raise RuntimeError("Database unavailable")

    category = str(data.get("category") or "Other").strip()
    limit = safe_parse_amount(data.get("monthly_limit"))
    if limit <= 0:
        raise ValueError("Monthly budget limit must be greater than zero.")

    month = str(data.get("month") or datetime.now().strftime("%Y-%m")).strip()
    thresholds = data.get("alert_thresholds") or [70, 90, 100]

    budget_doc = {
        "user_id": user_id,
        "category": category,
        "monthly_limit": round(limit, 2),
        "month": month,
        "alert_thresholds": thresholds,
        "alert_on_70": 70 in thresholds,
        "alert_on_90": 90 in thresholds,
        "alert_on_100": 100 in thresholds,
        "notes": str(data.get("notes") or "").strip(),
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
    }

    # Upsert by category + month (+ user_id if present)
    filter_q: Dict[str, Any] = {"category": category, "month": month}
    if user_id:
        filter_q["user_id"] = user_id

    res = budgets_collection.update_one(filter_q, {"$set": budget_doc}, upsert=True)
    if res.upserted_id:
        budget_doc["id"] = str(res.upserted_id)
    else:
        existing = budgets_collection.find_one(filter_q)
        budget_doc["id"] = str(existing["_id"]) if existing else "saved"

    return budget_doc


def update_budget(budget_id: str, data: Dict[str, Any], user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Update an existing category budget."""
    if budgets_collection is None:
        raise RuntimeError("Database unavailable")

    try:
        oid = ObjectId(budget_id)
    except Exception:
        return None

    update_fields: Dict[str, Any] = {"updated_at": datetime.now().isoformat()}

    if "category" in data:
        update_fields["category"] = str(data["category"]).strip()
    if "monthly_limit" in data:
        lim = safe_parse_amount(data["monthly_limit"])
        if lim <= 0:
            raise ValueError("Limit must be greater than zero.")
        update_fields["monthly_limit"] = round(lim, 2)
    if "month" in data:
        update_fields["month"] = str(data["month"]).strip()
    if "alert_thresholds" in data:
        ths = data["alert_thresholds"]
        update_fields["alert_thresholds"] = ths
        update_fields["alert_on_70"] = 70 in ths
        update_fields["alert_on_90"] = 90 in ths
        update_fields["alert_on_100"] = 100 in ths
    if "notes" in data:
        update_fields["notes"] = str(data["notes"]).strip()

    filter_q: Dict[str, Any] = {"_id": oid}
    if user_id:
        filter_q["user_id"] = user_id

    res = budgets_collection.update_one(filter_q, {"$set": update_fields})
    if res.matched_count == 0:
        return None

    doc = budgets_collection.find_one({"_id": oid})
    return serialize_budget(doc) if doc else None


def delete_budget(budget_id: str, user_id: Optional[str] = None) -> bool:
    """Delete a category budget."""
    if budgets_collection is None:
        return False
    try:
        oid = ObjectId(budget_id)
    except Exception:
        return False

    filter_q: Dict[str, Any] = {"_id": oid}
    if user_id:
        filter_q["user_id"] = user_id

    res = budgets_collection.delete_one(filter_q)
    return res.deleted_count > 0


def calculate_budget_utilization(
    transactions: List[Dict[str, Any]],
    user_id: Optional[str] = None,
    month: Optional[str] = None,
    budgets: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Calculate actual spend against all active budgets for the given month.
    """
    target_month = month or datetime.now().strftime("%Y-%m")
    if budgets is None:
        budgets = get_all_budgets(user_id=user_id, month=target_month)

    # Compute actual spend for target month grouped by category
    cat_spent: Dict[str, float] = {}
    for tx in transactions:
        dt = safe_parse_date(tx.get("date"))
        amt = safe_parse_amount(tx.get("amount"))
        if dt and dt.strftime("%Y-%m") == target_month and amt > 0:
            if classify_transaction_type(tx) == "expense":
                cat = str(tx.get("category") or "Other").strip()
                cat_spent[cat] = cat_spent.get(cat, 0.0) + amt

    total_budgeted = 0.0
    total_spent_budgeted = 0.0
    items = []

    for b in budgets:
        cat = b["category"]
        lim = b["monthly_limit"]
        spent = round(cat_spent.get(cat, 0.0), 2)
        remaining = round(max(0.0, lim - spent), 2)
        utilization = round((spent / lim * 100.0), 1) if lim > 0 else 0.0

        if utilization >= 100.0:
            status = "exceeded"
        elif utilization >= 90.0:
            status = "warning_90"
        elif utilization >= 70.0:
            status = "warning_70"
        else:
            status = "safe"

        total_budgeted += lim
        total_spent_budgeted += spent

        items.append({
            **b,
            "spent": spent,
            "remaining": remaining,
            "utilization_percentage": utilization,
            "status": status,
        })

    overall_utilization = round((total_spent_budgeted / total_budgeted * 100.0), 1) if total_budgeted > 0 else 0.0

    return {
        "month": target_month,
        "total_budgeted": round(total_budgeted, 2),
        "total_spent": round(total_spent_budgeted, 2),
        "overall_utilization_percentage": overall_utilization,
        "budgets_count": len(items),
        "exceeded_count": sum(1 for i in items if i["status"] == "exceeded"),
        "warning_count": sum(1 for i in items if i["status"] in ["warning_70", "warning_90"]),
        "items": items,
    }
