"""
Month-over-Month Comparison Engine.
Compares:
- Current month vs Previous month
- Current month vs Same month last year (when data exists)
- Current month vs 3-month rolling average
- Category-wise and merchant-wise comparative trends
- Incomplete current month normalization & zero baseline safeguards
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
from .expenditure_analyzer import (
    analyze_monthly_expenditure,
    _compute_single_month_summary,
    safe_parse_date,
    get_month_key,
)


def compare_monthly_periods(
    transactions: List[Dict[str, Any]],
    target_month: Optional[str] = None
) -> Dict[str, Any]:
    """
    Comprehensive multi-period comparative analysis.
    """
    if not transactions:
        return {
            "status": "insufficient_data",
            "message": "No transaction history available for comparison.",
            "target_month": target_month or datetime.now().strftime("%Y-%m"),
            "comparisons": {},
        }

    # Group by month
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for tx in transactions:
        dt = safe_parse_date(tx.get("date"))
        if dt:
            m_key = get_month_key(dt)
            if m_key not in grouped:
                grouped[m_key] = []
            grouped[m_key].append(tx)

    available_months = sorted(list(grouped.keys()))
    if not available_months:
        return {
            "status": "insufficient_data",
            "message": "No valid transaction dates found.",
            "target_month": target_month or datetime.now().strftime("%Y-%m"),
            "comparisons": {},
        }

    if not target_month or target_month not in grouped:
        selected_month = available_months[-1]
    else:
        selected_month = target_month

    current_summary = _compute_single_month_summary(selected_month, grouped[selected_month])
    curr_idx = available_months.index(selected_month)

    # 1. Previous Month Comparison
    prev_month_comp = None
    if curr_idx > 0:
        prev_m = available_months[curr_idx - 1]
        prev_summary = _compute_single_month_summary(prev_m, grouped[prev_m])
        prev_month_comp = _compare_two_summaries(current_summary, prev_summary, "Previous Month")

    # 2. Same Month Last Year (e.g. 2026-03 vs 2025-03)
    same_month_last_year_comp = None
    try:
        cur_dt = datetime.strptime(selected_month, "%Y-%m")
        last_year_key = f"{cur_dt.year - 1}-{cur_dt.month:02d}"
        if last_year_key in grouped:
            ly_summary = _compute_single_month_summary(last_year_key, grouped[last_year_key])
            same_month_last_year_comp = _compare_two_summaries(current_summary, ly_summary, "Same Month Last Year")
    except Exception:
        pass

    # 3. 3-Month Rolling Average Comparison
    three_month_avg_comp = None
    prior_3_keys = [available_months[i] for i in range(max(0, curr_idx - 3), curr_idx)]
    if prior_3_keys:
        three_month_avg_comp = _compare_against_rolling_average(current_summary, prior_3_keys, grouped)

    # 4. Equivalent Period Adjustment (for incomplete ongoing months)
    normalized_comparison = None
    if current_summary.get("is_partial_month") and prev_month_comp:
        elapsed = current_summary["days_elapsed"]
        total_days = current_summary["days_in_month"]
        # Project full month based on daily run-rate
        run_rate_projection = current_summary["average_daily_expenditure"] * total_days
        normalized_comparison = {
            "elapsed_days": elapsed,
            "total_days_in_month": total_days,
            "current_spend_to_date": current_summary["total_expenditure"],
            "projected_full_month_spend": round(run_rate_projection, 2),
            "previous_full_month_spend": prev_month_comp["baseline_expenditure"],
            "projected_difference": round(run_rate_projection - prev_month_comp["baseline_expenditure"], 2),
            "note": f"Current month is ongoing ({elapsed}/{total_days} days). Comparison provides both current actuals and projected run-rate."
        }

    return {
        "status": "ok",
        "target_month": selected_month,
        "target_month_label": current_summary["month_label"],
        "current_expenditure": current_summary["total_expenditure"],
        "available_months": available_months,
        "comparisons": {
            "previous_month": prev_month_comp,
            "same_month_last_year": same_month_last_year_comp,
            "three_month_average": three_month_avg_comp,
            "normalized_projection": normalized_comparison,
        },
        "has_sufficient_history": len(available_months) >= 2,
    }


def _compare_two_summaries(
    current: Dict[str, Any],
    baseline: Dict[str, Any],
    comparison_name: str
) -> Dict[str, Any]:
    """Helper to compare current summary with a baseline summary."""
    curr_spend = current["total_expenditure"]
    base_spend = baseline["total_expenditure"]

    abs_diff = curr_spend - base_spend
    if base_spend > 0:
        pct_change = (abs_diff / base_spend) * 100.0
    else:
        pct_change = 100.0 if curr_spend > 0 else 0.0

    # Category comparisons
    curr_cats = {c["category"]: c["amount"] for c in current["top_categories"]}
    base_cats = {c["category"]: c["amount"] for c in baseline["top_categories"]}
    all_cats = set(curr_cats.keys()) | set(base_cats.keys())

    cat_changes = []
    for cat in all_cats:
        c_val = curr_cats.get(cat, 0.0)
        b_val = base_cats.get(cat, 0.0)
        diff = c_val - b_val
        pct = ((diff / b_val) * 100.0) if b_val > 0 else (100.0 if c_val > 0 else 0.0)
        cat_changes.append({
            "category": cat,
            "current": c_val,
            "baseline": b_val,
            "difference": round(diff, 2),
            "percentage": round(pct, 1),
        })

    cat_changes.sort(key=lambda x: x["difference"], reverse=True)

    # Merchant comparisons
    curr_merchants = {m["merchant"]: m["amount"] for m in current["top_merchants"]}
    base_merchants = {m["merchant"]: m["amount"] for m in baseline["top_merchants"]}
    all_merchants = set(curr_merchants.keys()) | set(base_merchants.keys())

    merchant_changes = []
    for m in all_merchants:
        c_val = curr_merchants.get(m, 0.0)
        b_val = base_merchants.get(m, 0.0)
        diff = c_val - b_val
        merchant_changes.append({
            "merchant": m,
            "current": c_val,
            "baseline": b_val,
            "difference": round(diff, 2),
        })
    merchant_changes.sort(key=lambda x: x["difference"], reverse=True)

    return {
        "comparison_type": comparison_name,
        "baseline_month": baseline.get("month"),
        "baseline_month_label": baseline.get("month_label"),
        "baseline_expenditure": round(base_spend, 2),
        "current_expenditure": round(curr_spend, 2),
        "absolute_difference": round(abs_diff, 2),
        "percentage_change": round(pct_change, 1),
        "direction": "increased" if abs_diff > 0 else ("decreased" if abs_diff < 0 else "unchanged"),
        "top_category_increases": [c for c in cat_changes if c["difference"] > 0][:5],
        "top_category_decreases": [c for c in sorted(cat_changes, key=lambda x: x["difference"]) if c["difference"] < 0][:5],
        "top_merchant_increases": [m for m in merchant_changes if m["difference"] > 0][:5],
    }


def _compare_against_rolling_average(
    current: Dict[str, Any],
    prior_keys: List[str],
    grouped: Dict[str, List[Dict[str, Any]]]
) -> Dict[str, Any]:
    """Compare against average of up to 3 prior months."""
    prior_summaries = [_compute_single_month_summary(k, grouped[k]) for k in prior_keys]
    avg_spend = sum(s["total_expenditure"] for s in prior_summaries) / len(prior_summaries)

    curr_spend = current["total_expenditure"]
    abs_diff = curr_spend - avg_spend
    pct_change = ((abs_diff / avg_spend) * 100.0) if avg_spend > 0 else (100.0 if curr_spend > 0 else 0.0)

    # Average category spending over prior months
    prior_cat_totals: Dict[str, float] = {}
    for s in prior_summaries:
        for c in s["top_categories"]:
            cat = c["category"]
            prior_cat_totals[cat] = prior_cat_totals.get(cat, 0.0) + c["amount"]

    avg_cat_spend = {cat: tot / len(prior_summaries) for cat, tot in prior_cat_totals.items()}
    curr_cats = {c["category"]: c["amount"] for c in current["top_categories"]}

    all_cats = set(curr_cats.keys()) | set(avg_cat_spend.keys())
    cat_diffs = []
    for cat in all_cats:
        c_val = curr_cats.get(cat, 0.0)
        avg_val = avg_cat_spend.get(cat, 0.0)
        diff = c_val - avg_val
        pct = ((diff / avg_val) * 100.0) if avg_val > 0 else (100.0 if c_val > 0 else 0.0)
        cat_diffs.append({
            "category": cat,
            "current": round(c_val, 2),
            "3_month_avg": round(avg_val, 2),
            "difference": round(diff, 2),
            "percentage": round(pct, 1),
        })

    cat_diffs.sort(key=lambda x: x["difference"], reverse=True)

    return {
        "comparison_type": f"Previous {len(prior_keys)}-Month Average",
        "months_evaluated": prior_keys,
        "baseline_expenditure": round(avg_spend, 2),
        "current_expenditure": round(curr_spend, 2),
        "absolute_difference": round(abs_diff, 2),
        "percentage_change": round(pct_change, 1),
        "direction": "increased" if abs_diff > 0 else ("decreased" if abs_diff < 0 else "unchanged"),
        "top_category_deviations": cat_diffs[:5],
    }

