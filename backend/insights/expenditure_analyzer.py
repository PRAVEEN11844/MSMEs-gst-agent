"""
Monthly Financial Expenditure Analysis Engine.
Analyzes transaction data grouped by calendar month.
"""

from datetime import datetime, date
from typing import List, Dict, Any, Optional
import calendar
import re


def safe_parse_amount(val: Any) -> float:
    """Parse amount into float safely."""
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    cleaned = re.sub(r"[^0-9.\-]", "", str(val))
    try:
        return float(cleaned)
    except (ValueError, TypeError):
        return 0.0


def safe_parse_date(date_str: Any) -> Optional[datetime]:
    """Parse date string in various formats."""
    if not date_str:
        return None
    if isinstance(date_str, datetime):
        return date_str
    if isinstance(date_str, date):
        return datetime.combine(date_str, datetime.min.time())

    cleaned = str(date_str).strip()
    formats = [
        "%b %d, %Y",
        "%B %d, %Y",
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%d-%b-%Y",
        "%d-%B-%Y",
        "%Y/%m/%d",
        "%d.%m.%Y",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(cleaned, fmt)
        except ValueError:
            continue
    # Try ISO substring if format is like 2026-10-31T20:23:45
    if len(cleaned) >= 10:
        try:
            return datetime.strptime(cleaned[:10], "%Y-%m-%d")
        except ValueError:
            pass
    return None


def classify_transaction_type(tx: Dict[str, Any]) -> str:
    """
    Classify transaction as 'expense', 'income', 'refund', or 'transfer'.
    Does not blindly assume all transactions are expenses.
    """
    cat = str(tx.get("category") or "").strip().lower()
    merchant = str(tx.get("merchant") or "").strip().lower()
    amount = safe_parse_amount(tx.get("amount"))

    # Explicit income categories
    income_keywords = ["income", "salary", "revenue", "deposit", "sales", "client payment", "dividend", "interest"]
    if any(k in cat for k in income_keywords) or any(k in merchant for k in income_keywords):
        return "income"

    # Explicit refunds
    if "refund" in cat or "refund" in merchant or amount < 0:
        return "refund"

    # Transfers
    if "transfer" in cat or "self transfer" in merchant:
        return "transfer"

    return "expense"


def get_month_key(dt: datetime) -> str:
    """Return YYYY-MM key."""
    return dt.strftime("%Y-%m")


def analyze_monthly_expenditure(
    transactions: List[Dict[str, Any]],
    selected_month: Optional[str] = None
) -> Dict[str, Any]:
    """
    Analyze transactions grouped by calendar month.
    Returns:
      - available_months: list of sorted month keys (YYYY-MM)
      - selected_month: the analyzed month
      - current: monthly summary for selected_month
      - comparison: month-over-month comparison against previous month if available
      - monthly_trend: chronological array of all monthly totals for charting
    """
    if not transactions:
        return {
            "available_months": [],
            "selected_month": selected_month or datetime.now().strftime("%Y-%m"),
            "current": _empty_month_summary(selected_month or datetime.now().strftime("%Y-%m")),
            "comparison": None,
            "monthly_trend": [],
            "data_status": "empty",
        }

    # Group by month
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    unparsed_date_txns: List[Dict[str, Any]] = []

    for tx in transactions:
        dt = safe_parse_date(tx.get("date"))
        if dt:
            m_key = get_month_key(dt)
            if m_key not in grouped:
                grouped[m_key] = []
            grouped[m_key].append({**tx, "_parsed_dt": dt})
        else:
            unparsed_date_txns.append(tx)

    available_months = sorted(list(grouped.keys()))

    if not available_months:
        # Transactions exist but dates are not parseable
        fallback_month = datetime.now().strftime("%Y-%m")
        return {
            "available_months": [],
            "selected_month": fallback_month,
            "current": _empty_month_summary(fallback_month),
            "comparison": None,
            "monthly_trend": [],
            "data_status": "unparseable_dates",
            "unparsed_count": len(unparsed_date_txns),
        }

    # Pick selected month: if provided and in available_months, use it; else latest
    if not selected_month or selected_month not in grouped:
        target_month = available_months[-1]
    else:
        target_month = selected_month

    # Generate monthly summary for target month
    current_summary = _compute_single_month_summary(target_month, grouped[target_month])

    # Find previous month index
    curr_idx = available_months.index(target_month)
    comparison = None
    if curr_idx > 0:
        prev_month = available_months[curr_idx - 1]
        prev_summary = _compute_single_month_summary(prev_month, grouped[prev_month])
        comparison = _compute_mom_diff(current_summary, prev_summary)

    # Monthly trend for chart
    monthly_trend = []
    for m in available_months:
        s = _compute_single_month_summary(m, grouped[m])
        monthly_trend.append({
            "month": m,
            "month_label": datetime.strptime(m, "%Y-%m").strftime("%b %Y"),
            "total_expenditure": s["total_expenditure"],
            "total_income": s["total_income"],
            "net_cash_flow": s["net_cash_flow"],
            "transaction_count": s["transaction_count"],
        })

    return {
        "available_months": available_months,
        "selected_month": target_month,
        "current": current_summary,
        "comparison": comparison,
        "monthly_trend": monthly_trend,
        "data_status": "ok",
    }


def _empty_month_summary(month_key: str) -> Dict[str, Any]:
    return {
        "month": month_key,
        "month_label": datetime.strptime(month_key, "%Y-%m").strftime("%b %Y") if len(month_key) == 7 else month_key,
        "total_expenditure": 0.0,
        "total_income": None,
        "net_cash_flow": None,
        "average_daily_expenditure": 0.0,
        "highest_expenditure": None,
        "lowest_expenditure": None,
        "transaction_count": 0,
        "expense_count": 0,
        "income_count": 0,
        "top_categories": [],
        "top_merchants": [],
        "category_percentages": {},
        "recurring_expenditure": 0.0,
        "days_in_month": 30,
        "days_elapsed": 30,
        "is_partial_month": False,
    }


def _compute_single_month_summary(month_key: str, month_txns: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute complete expenditure & income metrics for a given month."""
    dt_month = datetime.strptime(month_key, "%Y-%m")
    year, month = dt_month.year, dt_month.month
    _, total_days_in_month = calendar.monthrange(year, month)

    today = date.today()
    is_current_month = (today.year == year and today.month == month)
    days_elapsed = today.day if is_current_month else total_days_in_month

    total_expenditure = 0.0
    total_income = 0.0
    has_income = False
    expense_txns = []
    income_txns = []

    category_totals: Dict[str, float] = {}
    merchant_totals: Dict[str, Dict[str, Any]] = {}
    recurring_expenditure = 0.0

    for tx in month_txns:
        amt = safe_parse_amount(tx.get("amount"))
        tx_type = classify_transaction_type(tx)

        if tx_type == "income":
            has_income = True
            total_income += amt
            income_txns.append(tx)
        elif tx_type == "refund":
            # Reduces total expenditure
            total_expenditure -= abs(amt)
        else:
            # Standard expense
            total_expenditure += abs(amt)
            expense_txns.append({**tx, "_parsed_amt": abs(amt)})

            # Category aggregation
            cat = str(tx.get("category") or "Uncategorized").strip()
            category_totals[cat] = category_totals.get(cat, 0.0) + abs(amt)

            # Merchant aggregation
            m_name = str(tx.get("merchant") or "Unknown").strip()
            if m_name not in merchant_totals:
                merchant_totals[m_name] = {"merchant": m_name, "total_amount": 0.0, "count": 0}
            merchant_totals[m_name]["total_amount"] += abs(amt)
            merchant_totals[m_name]["count"] += 1

            # Check if flagged as recurring
            if tx.get("is_recurring") or tx.get("frequency_days"):
                recurring_expenditure += abs(amt)

    # Highest & Lowest transactions
    highest_tx = None
    lowest_tx = None
    if expense_txns:
        sorted_by_amt = sorted(expense_txns, key=lambda x: x["_parsed_amt"], reverse=True)
        h = sorted_by_amt[0]
        l = sorted_by_amt[-1]
        highest_tx = {
            "merchant": h.get("merchant", "Unknown"),
            "amount": h["_parsed_amt"],
            "date": h.get("date", ""),
            "category": h.get("category", "Other"),
        }
        lowest_tx = {
            "merchant": l.get("merchant", "Unknown"),
            "amount": l["_parsed_amt"],
            "date": l.get("date", ""),
            "category": l.get("category", "Other"),
        }

    # Top categories sorted
    top_categories = []
    category_percentages = {}
    for cat, amt in sorted(category_totals.items(), key=lambda x: x[1], reverse=True):
        pct = (amt / total_expenditure * 100) if total_expenditure > 0 else 0.0
        top_categories.append({
            "category": cat,
            "amount": round(amt, 2),
            "percentage": round(pct, 1),
        })
        category_percentages[cat] = round(pct, 1)

    # Top merchants sorted
    top_merchants = []
    for m_data in sorted(merchant_totals.values(), key=lambda x: x["total_amount"], reverse=True)[:10]:
        pct = (m_data["total_amount"] / total_expenditure * 100) if total_expenditure > 0 else 0.0
        top_merchants.append({
            "merchant": m_data["merchant"],
            "amount": round(m_data["total_amount"], 2),
            "count": m_data["count"],
            "percentage": round(pct, 1),
        })

    # Average daily expenditure
    divisor_days = max(1, days_elapsed)
    average_daily = total_expenditure / divisor_days

    # Net cash flow
    net_cash_flow = (total_income - total_expenditure) if has_income else None

    return {
        "month": month_key,
        "month_label": dt_month.strftime("%B %Y"),
        "total_expenditure": round(total_expenditure, 2),
        "total_income": round(total_income, 2) if has_income else None,
        "net_cash_flow": round(net_cash_flow, 2) if net_cash_flow is not None else None,
        "average_daily_expenditure": round(average_daily, 2),
        "highest_expenditure": highest_tx,
        "lowest_expenditure": lowest_tx,
        "transaction_count": len(month_txns),
        "expense_count": len(expense_txns),
        "income_count": len(income_txns),
        "top_categories": top_categories,
        "top_merchants": top_merchants,
        "category_percentages": category_percentages,
        "recurring_expenditure": round(recurring_expenditure, 2),
        "days_in_month": total_days_in_month,
        "days_elapsed": days_elapsed,
        "is_partial_month": is_current_month,
    }


def _compute_mom_diff(current: Dict[str, Any], previous: Dict[str, Any]) -> Dict[str, Any]:
    """Compute difference and identify largest increase driver."""
    curr_total = current["total_expenditure"]
    prev_total = previous["total_expenditure"]

    abs_diff = curr_total - prev_total
    if prev_total > 0:
        pct_change = (abs_diff / prev_total) * 100.0
    else:
        pct_change = 100.0 if curr_total > 0 else 0.0

    # Category comparison
    curr_cats = {c["category"]: c["amount"] for c in current["top_categories"]}
    prev_cats = {c["category"]: c["amount"] for c in previous["top_categories"]}
    all_cats = set(curr_cats.keys()) | set(prev_cats.keys())

    cat_diffs = []
    for cat in all_cats:
        c_amt = curr_cats.get(cat, 0.0)
        p_amt = prev_cats.get(cat, 0.0)
        diff = c_amt - p_amt
        cat_pct = ((diff / p_amt) * 100.0) if p_amt > 0 else (100.0 if c_amt > 0 else 0.0)
        cat_diffs.append({
            "category": cat,
            "current_amount": c_amt,
            "previous_amount": p_amt,
            "absolute_change": round(diff, 2),
            "percentage_change": round(cat_pct, 1),
        })

    cat_diffs.sort(key=lambda x: x["absolute_change"], reverse=True)
    largest_inc_cat = cat_diffs[0] if (cat_diffs and cat_diffs[0]["absolute_change"] > 0) else None

    # Merchant comparison
    curr_merchants = {m["merchant"]: m["amount"] for m in current["top_merchants"]}
    prev_merchants = {m["merchant"]: m["amount"] for m in previous["top_merchants"]}
    all_merchants = set(curr_merchants.keys()) | set(prev_merchants.keys())

    merchant_diffs = []
    for m in all_merchants:
        c_amt = curr_merchants.get(m, 0.0)
        p_amt = prev_merchants.get(m, 0.0)
        diff = c_amt - p_amt
        merchant_diffs.append({
            "merchant": m,
            "current_amount": c_amt,
            "previous_amount": p_amt,
            "absolute_change": round(diff, 2),
        })
    merchant_diffs.sort(key=lambda x: x["absolute_change"], reverse=True)
    largest_inc_merchant = merchant_diffs[0] if (merchant_diffs and merchant_diffs[0]["absolute_change"] > 0) else None

    # Natural language explanation
    explanation = _generate_mom_explanation(current, previous, abs_diff, pct_change, largest_inc_cat, largest_inc_merchant)

    return {
        "previous_month": previous["month"],
        "previous_month_label": previous["month_label"],
        "previous_expenditure": prev_total,
        "current_expenditure": curr_total,
        "absolute_difference": round(abs_diff, 2),
        "percentage_change": round(pct_change, 1),
        "direction": "increased" if abs_diff > 0 else ("decreased" if abs_diff < 0 else "unchanged"),
        "largest_increase_category": largest_inc_cat,
        "largest_increase_merchant": largest_inc_merchant,
        "category_breakdown": cat_diffs,
        "explanation": explanation,
        "is_partial_comparison": current.get("is_partial_month", False),
    }


def _generate_mom_explanation(
    current: Dict[str, Any],
    previous: Dict[str, Any],
    abs_diff: float,
    pct_change: float,
    largest_cat: Optional[Dict[str, Any]],
    largest_merchant: Optional[Dict[str, Any]]
) -> str:
    direction = "increased" if abs_diff > 0 else "decreased"
    abs_val = abs(abs_diff)
    pct_val = abs(pct_change)

    if abs_diff == 0:
        return f"Expenditure for {current['month_label']} remained identical to {previous['month_label']} at ₹{current['total_expenditure']:,.2f}."

    parts = [
        f"Your total expenditure {direction} by ₹{abs_val:,.2f} ({pct_val:.1f}%) in {current['month_label']} compared to {previous['month_label']}."
    ]

    if current.get("is_partial_month"):
        parts.append(f"(Note: {current['month_label']} is currently ongoing; {current['days_elapsed']} days elapsed).")

    if largest_cat and largest_cat["absolute_change"] > 0:
        parts.append(
            f"The largest spending increase occurred in **{largest_cat['category']}** (+₹{largest_cat['absolute_change']:,.2f})."
        )
    if largest_merchant and largest_merchant["absolute_change"] > 0:
        parts.append(
            f"Top merchant increase was with **{largest_merchant['merchant']}** (+₹{largest_merchant['absolute_change']:,.2f})."
        )

    return " ".join(parts)

