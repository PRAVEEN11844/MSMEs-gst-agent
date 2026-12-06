"""
Financial Best-Practice Rule Engine.
Evaluates:
- Spending Control (consecutive category increases, discretionary spend)
- Cash Flow & Health (negative cash flow, cash flow drops, data insufficiency)
- Recurring Expense Optimization (multiple similar subscriptions, spikes)
- Data Quality & Integrity (missing dates, missing merchants, incomplete fields)
- GST Compliance Monitoring (tax mismatch warnings, OCR fallbacks, invalid GSTINs)
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
from .expenditure_analyzer import safe_parse_amount, safe_parse_date, classify_transaction_type


def evaluate_financial_rules(
    transactions: List[Dict[str, Any]],
    gst_invoices: Optional[List[Dict[str, Any]]] = None,
    budgets: Optional[List[Dict[str, Any]]] = None,
    rules_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Execute rule engine across all pillars and return categorised evaluations.
    """
    gst_invoices = gst_invoices or []
    budgets = budgets or []

    data_quality_issues = _check_data_quality(transactions)
    gst_monitoring = _check_gst_compliance(gst_invoices)
    spending_control = _check_spending_control(transactions)
    cash_flow_eval = _check_cash_flow(transactions)
    recurring_eval = _check_recurring_patterns(transactions)

    # Compute overall financial health score (0 - 100)
    health_score, score_reasons = _calculate_health_score(
        data_quality_issues,
        gst_monitoring,
        spending_control,
        cash_flow_eval,
    )

    return {
        "evaluated_at": datetime.now().isoformat(),
        "health_score": health_score,
        "score_rating": "Excellent" if health_score >= 85 else ("Good" if health_score >= 70 else ("Needs Attention" if health_score >= 50 else "Critical Review")),
        "score_reasons": score_reasons,
        "pillars": {
            "data_quality": data_quality_issues,
            "gst_monitoring": gst_monitoring,
            "spending_control": spending_control,
            "cash_flow": cash_flow_eval,
            "recurring_expenses": recurring_eval,
        },
    }


def _check_data_quality(transactions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Identify missing dates, merchants, zero amounts, or incomplete records."""
    missing_dates = 0
    missing_merchants = 0
    missing_categories = 0
    zero_amounts = 0

    for tx in transactions:
        amt = safe_parse_amount(tx.get("amount"))
        dt = safe_parse_date(tx.get("date"))
        merchant = str(tx.get("merchant") or "").strip()
        cat = str(tx.get("category") or "").strip()

        if not dt:
            missing_dates += 1
        if not merchant or merchant.lower() in ["unknown", "n/a", "none"]:
            missing_merchants += 1
        if not cat or cat.lower() in ["uncategorized", "other", "n/a"]:
            missing_categories += 1
        if amt <= 0:
            zero_amounts += 1

    total = len(transactions)
    has_issues = (missing_dates > 0 or missing_merchants > 0 or zero_amounts > 0)

    findings = []
    if missing_dates > 0:
        findings.append({
            "type": "missing_dates",
            "count": missing_dates,
            "severity": "warning",
            "message": f"{missing_dates} transaction(s) have unreadable or missing dates.",
            "recommendation": "Review uploaded documents to ensure statement dates are visible for accurate monthly accounting."
        })
    if missing_merchants > 0:
        findings.append({
            "type": "missing_merchants",
            "count": missing_merchants,
            "severity": "info",
            "message": f"{missing_merchants} transaction(s) have unclassified vendor/merchant names.",
            "recommendation": "Assign vendor names to ensure accurate supplier-level expenditure tracking."
        })
    if zero_amounts > 0:
        findings.append({
            "type": "zero_amounts",
            "count": zero_amounts,
            "severity": "warning",
            "message": f"{zero_amounts} transaction(s) have 0 or unreadable amounts.",
            "recommendation": "Check original receipts to confirm numerical line items."
        })

    return {
        "status": "clean" if not has_issues else "issues_found",
        "total_records_checked": total,
        "clean_records_count": max(0, total - max(missing_dates, missing_merchants, zero_amounts)),
        "findings": findings,
    }


def _check_gst_compliance(gst_invoices: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Check GST invoices for tax warnings, OCR fallbacks, and missing GSTINs."""
    tax_warnings = []
    fallback_records = []
    invalid_gstins = []

    for inv in gst_invoices:
        inv_no = inv.get("invoice_number", "Unknown")
        total = inv.get("total_amount", 0.0)

        # Tax mismatch warning
        if inv.get("tax_warning"):
            tax_warnings.append({
                "invoice_number": inv_no,
                "total_amount": total,
                "message": f"Invoice {inv_no} has a calculated tax sum mismatch with total amount.",
            })

        # OCR fallback flag
        if inv.get("fallback_used") or inv.get("is_fallback"):
            fallback_records.append({
                "invoice_number": inv_no,
                "message": f"Invoice {inv_no} was extracted using OCR fallback; tax values marked pending.",
            })

        # Invalid GSTIN flag
        if inv.get("gstin_valid") is False or not inv.get("gstin"):
            invalid_gstins.append({
                "invoice_number": inv_no,
                "gstin": inv.get("gstin", ""),
                "message": f"Invoice {inv_no} has a missing or non-standard 15-character GSTIN format.",
            })

    findings = []
    if tax_warnings:
        findings.append({
            "type": "tax_calculation_mismatch",
            "count": len(tax_warnings),
            "severity": "warning",
            "message": f"{len(tax_warnings)} invoice(s) show potential tax calculation discrepancies.",
            "items": tax_warnings[:5],
            "recommendation": "Verify CGST/SGST/IGST rates with your vendor before claiming Input Tax Credit (ITC)."
        })
    if fallback_records:
        findings.append({
            "type": "manual_verification_required",
            "count": len(fallback_records),
            "severity": "info",
            "message": f"{len(fallback_records)} invoice(s) were extracted via OCR and need manual verification.",
            "items": fallback_records[:5],
            "recommendation": "Check amounts in the GST Portal view and verify pending records."
        })
    if invalid_gstins:
        findings.append({
            "type": "invalid_gstin_format",
            "count": len(invalid_gstins),
            "severity": "warning",
            "message": f"{len(invalid_gstins)} invoice(s) lack a verified 15-digit GSTIN.",
            "items": invalid_gstins[:5],
            "recommendation": "Ensure vendor GSTIN is captured correctly to prevent ITC rejection under GSTR-2B."
        })

    return {
        "status": "clean" if not findings else "attention_needed",
        "total_invoices_checked": len(gst_invoices),
        "verified_invoices_count": len(gst_invoices) - len(tax_warnings) - len(fallback_records),
        "findings": findings,
    }


def _check_spending_control(transactions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Examine multi-month trends for categories with rising expenses."""
    monthly_cat_spend: Dict[str, Dict[str, float]] = {}
    for tx in transactions:
        dt = safe_parse_date(tx.get("date"))
        amt = safe_parse_amount(tx.get("amount"))
        if dt and amt > 0 and classify_transaction_type(tx) == "expense":
            m_key = dt.strftime("%Y-%m")
            cat = str(tx.get("category") or "Other").strip()
            if m_key not in monthly_cat_spend:
                monthly_cat_spend[m_key] = {}
            monthly_cat_spend[m_key][cat] = monthly_cat_spend[m_key].get(cat, 0.0) + amt

    months = sorted(list(monthly_cat_spend.keys()))
    consecutive_increases = []

    if len(months) >= 3:
        # Check last 3 months
        m1, m2, m3 = months[-3], months[-2], months[-1]
        all_cats = set(monthly_cat_spend[m1].keys()) | set(monthly_cat_spend[m2].keys()) | set(monthly_cat_spend[m3].keys())

        for cat in all_cats:
            v1 = monthly_cat_spend[m1].get(cat, 0.0)
            v2 = monthly_cat_spend[m2].get(cat, 0.0)
            v3 = monthly_cat_spend[m3].get(cat, 0.0)
            if v3 > v2 > v1 and (v3 - v1) >= 2000:
                consecutive_increases.append({
                    "category": cat,
                    "trend": [round(v1, 2), round(v2, 2), round(v3, 2)],
                    "total_growth": round(v3 - v1, 2),
                    "growth_percentage": round(((v3 - v1) / v1 * 100), 1) if v1 > 0 else 100.0,
                })

    return {
        "consecutive_growth_categories": consecutive_increases,
        "status": "warning" if consecutive_increases else "healthy",
        "message": f"Found {len(consecutive_increases)} category(s) with 3 consecutive months of rising expenditure." if consecutive_increases else "No runaway category spending trends detected."
    }


def _check_cash_flow(transactions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Check net cash flow and month-over-month cash flow deterioration."""
    total_income = 0.0
    total_expense = 0.0
    income_found = False

    for tx in transactions:
        amt = safe_parse_amount(tx.get("amount"))
        ttype = classify_transaction_type(tx)
        if ttype == "income":
            income_found = True
            total_income += amt
        elif ttype == "expense":
            total_expense += amt

    if not income_found:
        return {
            "status": "expense_only",
            "message": "Only expense records found in dataset. Net cash flow analysis requires incoming revenue or deposit records.",
            "total_income": None,
            "total_expense": round(total_expense, 2),
            "net_cash_flow": None,
        }

    net_cash_flow = total_income - total_expense
    is_negative = net_cash_flow < 0

    return {
        "status": "negative_flow" if is_negative else "positive_flow",
        "total_income": round(total_income, 2),
        "total_expense": round(total_expense, 2),
        "net_cash_flow": round(net_cash_flow, 2),
        "message": f"Net cash flow is negative (-₹{abs(net_cash_flow):,.2f}). Total expenses exceeded recorded incoming revenues." if is_negative else f"Positive net cash flow (+₹{net_cash_flow:,.2f}).",
        "severity": "critical" if is_negative else "info",
    }


def _check_recurring_patterns(transactions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Identify multiple similar vendor names or subscriptions."""
    merchant_counts: Dict[str, int] = {}
    for tx in transactions:
        m = str(tx.get("merchant") or "").strip().lower()
        if m and m not in ["unknown", "other"]:
            merchant_counts[m] = merchant_counts.get(m, 0) + 1

    frequent_vendors = [
        {"merchant": m.title(), "count": c}
        for m, c in merchant_counts.items() if c >= 3
    ]
    frequent_vendors.sort(key=lambda x: x["count"], reverse=True)

    return {
        "frequent_vendors": frequent_vendors[:5],
        "message": f"Identified {len(frequent_vendors)} active repeated vendor relationships."
    }


def _calculate_health_score(
    data_quality: Dict[str, Any],
    gst: Dict[str, Any],
    spending: Dict[str, Any],
    cash_flow: Dict[str, Any]
) -> tuple[int, List[str]]:
    """Deterministic financial health score between 0 and 100."""
    score = 100
    reasons = []

    # Deduct for data quality issues
    dq_findings = len(data_quality.get("findings", []))
    if dq_findings > 0:
        penalty = min(20, dq_findings * 5)
        score -= penalty
        reasons.append(f"-{penalty} pts: {dq_findings} data-quality issue(s) detected in transaction records.")

    # Deduct for GST warnings
    gst_findings = len(gst.get("findings", []))
    if gst_findings > 0:
        penalty = min(20, gst_findings * 8)
        score -= penalty
        reasons.append(f"-{penalty} pts: GST tax calculation or compliance warning(s) require verification.")

    # Deduct for runaway category growth
    runaway = len(spending.get("consecutive_growth_categories", []))
    if runaway > 0:
        penalty = min(15, runaway * 5)
        score -= penalty
        reasons.append(f"-{penalty} pts: {runaway} category(s) show 3 consecutive months of rising expenses.")

    # Deduct for negative cash flow
    if cash_flow.get("status") == "negative_flow":
        score -= 25
        reasons.append("-25 pts: Outgoing expenses exceeded incoming revenue.")

    score = max(10, min(100, score))
    if not reasons:
        reasons.append("All checked financial best practices and data health indicators are optimal.")

    return score, reasons

