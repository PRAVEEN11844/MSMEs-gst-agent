"""
Monthly Financial Health Report Generator.
Generates an executive monthly financial health report with 100% deterministic numbers,
supported by an optional natural-language synthesis layer using Gemini AI with fallback.
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
import os
import json
from google import genai
from google.genai.errors import APIError, ClientError

from .expenditure_analyzer import (
    analyze_monthly_expenditure,
    _compute_single_month_summary,
    _compute_mom_diff,
    safe_parse_date,
    get_month_key,
)
from .comparison_engine import compare_monthly_periods
from .anomaly_detector import detect_spending_anomalies
from .budget_service import calculate_budget_utilization
from .financial_rules import evaluate_financial_rules


def generate_monthly_financial_report(
    transactions: List[Dict[str, Any]],
    month: Optional[str] = None,
    gst_invoices: Optional[List[Dict[str, Any]]] = None,
    budgets: Optional[List[Dict[str, Any]]] = None,
    recurring_payments: Optional[List[Dict[str, Any]]] = None,
    use_ai_synthesis: bool = True,
) -> Dict[str, Any]:
    """
    Generate an exhaustive Monthly Financial Health Report.
    Calculations are strictly deterministic.
    """
    # 1. Base expenditure analysis
    exp_analysis = analyze_monthly_expenditure(transactions, selected_month=month)
    target_month = exp_analysis["selected_month"]
    current = exp_analysis["current"]

    # 2. Multi-period comparison
    comp_analysis = compare_monthly_periods(transactions, target_month=target_month)

    # 3. Anomaly detection for this month
    all_alerts = detect_spending_anomalies(
        transactions=transactions,
        budgets=budgets,
        gst_invoices=gst_invoices,
        recurring_payments=recurring_payments,
    )

    # 4. Budget utilization
    budget_eval = calculate_budget_utilization(transactions, month=target_month)

    # 5. Financial best-practice rules
    rules_eval = evaluate_financial_rules(
        transactions=transactions,
        gst_invoices=gst_invoices,
        budgets=budgets,
    )

    # 6. Actionable recommendations (deterministic)
    actionable_suggestions = _generate_actionable_suggestions(
        current=current,
        comparison=exp_analysis.get("comparison"),
        alerts=all_alerts,
        budgets=budget_eval,
        health_score=rules_eval.get("health_score", 100),
    )

    # 7. Executive summary text (deterministic base)
    deterministic_summary = _build_deterministic_executive_summary(
        current=current,
        comparison=exp_analysis.get("comparison"),
        alerts=all_alerts,
        health_score=rules_eval.get("health_score", 100),
    )

    ai_narrative = None
    if use_ai_synthesis:
        ai_narrative = _try_gemini_report_narrative(
            month_label=current["month_label"],
            total_expenditure=current["total_expenditure"],
            comparison_text=exp_analysis.get("comparison", {}).get("explanation", ""),
            top_categories=current["top_categories"][:3],
            alerts_count=len(all_alerts),
            health_score=rules_eval.get("health_score", 100),
        )

    return {
        "report_id": f"REP_{target_month}",
        "generated_at": datetime.now().isoformat(),
        "month": target_month,
        "month_label": current["month_label"],
        "health_score": rules_eval.get("health_score", 100),
        "score_rating": rules_eval.get("score_rating", "Good"),
        "executive_summary": ai_narrative or deterministic_summary,
        "metrics": {
            "total_expenditure": current["total_expenditure"],
            "total_income": current["total_income"],
            "net_cash_flow": current["net_cash_flow"],
            "average_daily_expenditure": current["average_daily_expenditure"],
            "transaction_count": current["transaction_count"],
            "recurring_expenditure": current["recurring_expenditure"],
            "days_elapsed": current["days_elapsed"],
            "is_partial_month": current["is_partial_month"],
        },
        "top_categories": current["top_categories"][:5],
        "top_merchants": current["top_merchants"][:5],
        "comparison": exp_analysis.get("comparison"),
        "multi_period_comparison": comp_analysis.get("comparisons"),
        "budget_performance": budget_eval,
        "anomalies_and_alerts": all_alerts[:10],
        "actionable_suggestions": actionable_suggestions,
        "data_status": exp_analysis.get("data_status", "ok"),
    }


def _build_deterministic_executive_summary(
    current: Dict[str, Any],
    comparison: Optional[Dict[str, Any]],
    alerts: List[Dict[str, Any]],
    health_score: int
) -> str:
    month_name = current["month_label"]
    spend = current["total_expenditure"]
    tx_count = current["transaction_count"]

    sentences = [
        f"In {month_name}, total recorded business expenditure was ₹{spend:,.2f} across {tx_count} transaction(s)."
    ]

    if comparison:
        diff = comparison["absolute_difference"]
        pct = comparison["percentage_change"]
        dir_text = comparison["direction"]
        prev_label = comparison["previous_month_label"]
        if diff != 0:
            sentences.append(
                f"This represents a {dir_text} of ₹{abs(diff):,.2f} ({abs(pct):.1f}%) compared with {prev_label}."
            )
        else:
            sentences.append(f"Spending was unchanged compared to {prev_label}.")

    if current["top_categories"]:
        top_cat = current["top_categories"][0]
        sentences.append(
            f"The largest expenditure category was {top_cat['category']} totaling ₹{top_cat['amount']:,.2f} ({top_cat['percentage']}% of monthly spend)."
        )

    if alerts:
        sentences.append(
            f"Financial monitoring flagged {len(alerts)} item(s) requiring review, resulting in a health score of {health_score}/100."
        )
    else:
        sentences.append(
            f"No critical anomalies were detected, maintaining a sound financial health score of {health_score}/100."
        )

    return " ".join(sentences)


def _generate_actionable_suggestions(
    current: Dict[str, Any],
    comparison: Optional[Dict[str, Any]],
    alerts: List[Dict[str, Any]],
    budgets: Dict[str, Any],
    health_score: int,
) -> List[Dict[str, str]]:
    """Produce deterministic, context-specific financial suggestions."""
    suggestions = []

    # 1. Budget overrun suggestion
    exceeded = budgets.get("exceeded_count", 0)
    if exceeded > 0:
        suggestions.append({
            "title": "Enforce Budget Caps",
            "category": "Budgeting",
            "action": f"{exceeded} category budget(s) have been breached. Temporarily pause discretionary purchases to restore fiscal balance.",
        })

    # 2. Large MoM increase suggestion
    if comparison and comparison.get("direction") == "increased" and comparison.get("percentage_change", 0) >= 20:
        cat_inc = comparison.get("largest_increase_category")
        cat_name = cat_inc["category"] if cat_inc else "top categories"
        suggestions.append({
            "title": "Review Category Run-rate",
            "category": "Cost Control",
            "action": f"Expenditure rose sharply (+{comparison['percentage_change']:.1f}%). Audit vendor contracts and utility bills in {cat_name}.",
        })

    # 3. Duplicate transactions suggestion
    dup_alerts = [a for a in alerts if a.get("rule_code") == "DUPLICATE_CANDIDATE"]
    if dup_alerts:
        suggestions.append({
            "title": "Audit Duplicate Charges",
            "category": "Data Quality",
            "action": f"{len(dup_alerts)} potential duplicate transaction(s) were flagged. Review vendor statements before issuing payments.",
        })

    # 4. Recurring expense review
    if current.get("recurring_expenditure", 0) > 0:
        suggestions.append({
            "title": "Quarterly Subscription Audit",
            "category": "Recurring Expenses",
            "action": f"Recurring outlays account for ₹{current['recurring_expenditure']:,.2f}. Review active software and service subscriptions to prune unused licenses.",
        })

    if not suggestions:
        suggestions.append({
            "title": "Maintain Healthy Cash Reserves",
            "category": "General",
            "action": "Your spending patterns are stable. Continue allocating operating surplus toward an emergency reserve covering 3 months of OPEX.",
        })

    return suggestions[:4]


def _try_gemini_report_narrative(
    month_label: str,
    total_expenditure: float,
    comparison_text: str,
    top_categories: List[Dict[str, Any]],
    alerts_count: int,
    health_score: int
) -> Optional[str]:
    """
    Optional Gemini explanation. Strictly uses provided pre-computed numbers.
    Never invents new financial figures.
    """
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        return None

    try:
        client = genai.Client(api_key=api_key)
        top_cats_str = ", ".join([f"{c['category']}: ₹{c['amount']:,.2f}" for c in top_categories])
        prompt = f"""You are a professional financial advisor for MSMEs. Summarize the following monthly financial results in 3 concise, highly professional sentences:
Month: {month_label}
Total Expenditure: ₹{total_expenditure:,.2f}
MoM Comparison: {comparison_text}
Top Categories: {top_cats_str}
Alerts detected: {alerts_count}
Health Score: {health_score}/100

CRITICAL RULES:
- Use ONLY the exact numbers provided above.
- Do NOT invent or alter any figures.
- Keep tone professional, objective, and supportive.
"""
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        if response and response.text:
            return response.text.strip()
    except Exception as e:
        print(f"[Report AI] Gemini narrative skipped (using deterministic): {e}")

    return None

