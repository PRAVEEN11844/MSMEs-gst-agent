"""
Intelligent Spending Deviation and Anomaly Detection Engine.
Detects unusual financial patterns, duplicate candidates, recurring spikes,
and spending deviations with objective, non-accusatory terminology.
"""

from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import hashlib
from .expenditure_analyzer import safe_parse_amount, safe_parse_date, classify_transaction_type


def detect_spending_anomalies(
    transactions: List[Dict[str, Any]],
    budgets: Optional[List[Dict[str, Any]]] = None,
    gst_invoices: Optional[List[Dict[str, Any]]] = None,
    recurring_payments: Optional[List[Dict[str, Any]]] = None,
    thresholds: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Evaluate financial records against 10 spending deviation patterns.
    Returns a deduplicated list of structured financial alerts.
    """
    if not transactions:
        return []

    alerts: List[Dict[str, Any]] = []
    today_str = datetime.now().strftime("%Y-%m-%d")

    # Default configurable thresholds
    cfg = {
        "large_tx_multiplier": 3.0,          # 3x median expense
        "large_tx_absolute_min": 10000.0,    # or absolute >= 10,000
        "cat_spike_percentage": 35.0,        # 35% increase in category
        "cat_spike_min_amount": 3000.0,      # minimum absolute spike
        "mom_spike_percentage": 25.0,        # 25% total monthly increase
        "duplicate_window_days": 3,          # transactions within 3 days
        "rapid_merchant_count": 3,           # 3+ txns to same merchant in 48h
        "cash_high_threshold": 15000.0,      # cash withdrawal threshold
    }
    if thresholds:
        cfg.update(thresholds)

    # Pre-parse valid transactions
    parsed_txns = []
    for tx in transactions:
        amt = safe_parse_amount(tx.get("amount"))
        dt = safe_parse_date(tx.get("date"))
        tx_type = classify_transaction_type(tx)
        parsed_txns.append({
            **tx,
            "_amt": amt,
            "_dt": dt,
            "_type": tx_type,
            "_id_str": str(tx.get("id") or tx.get("_id") or ""),
        })

    expense_txns = [t for t in parsed_txns if t["_type"] == "expense" and t["_amt"] > 0]
    if not expense_txns:
        return []

    # -------------------------------------------------------------
    # 1. UNEXPECTEDLY LARGE TRANSACTIONS
    # -------------------------------------------------------------
    amounts = sorted([t["_amt"] for t in expense_txns])
    if len(amounts) >= 3:
        median_amt = amounts[len(amounts) // 2]
        large_cutoff = max(median_amt * cfg["large_tx_multiplier"], cfg["large_tx_absolute_min"])

        for tx in expense_txns:
            if tx["_amt"] >= large_cutoff:
                pct_above = ((tx["_amt"] - median_amt) / median_amt * 100.0) if median_amt > 0 else 0.0
                alerts.append(_build_alert(
                    rule_code="LARGE_TX",
                    title="Unexpectedly Large Transaction Detected",
                    description=f"A transaction of ₹{tx['_amt']:,.2f} at {tx.get('merchant', 'Unknown')} is significantly higher than your typical transaction size (median: ₹{median_amt:,.2f}).",
                    detected_amount=tx["_amt"],
                    previous_amount=median_amt,
                    deviation_percentage=round(pct_above, 1),
                    affected_category=tx.get("category"),
                    affected_merchant=tx.get("merchant"),
                    severity="warning" if tx["_amt"] < (large_cutoff * 2) else "critical",
                    suggested_action="Verify this large transaction against physical invoices or payment receipts.",
                    supporting_tx_ids=[tx["_id_str"]],
                    detection_date=tx.get("date", today_str),
                ))

    # -------------------------------------------------------------
    # 2. DUPLICATE-LOOKING TRANSACTIONS
    # -------------------------------------------------------------
    # Same merchant + exact same amount within duplicate_window_days
    for i in range(len(expense_txns)):
        for j in range(i + 1, len(expense_txns)):
            t1, t2 = expense_txns[i], expense_txns[j]
            m1 = str(t1.get("merchant") or "").strip().lower()
            m2 = str(t2.get("merchant") or "").strip().lower()

            if m1 and m1 == m2 and abs(t1["_amt"] - t2["_amt"]) < 0.01:
                # Check date closeness
                if t1["_dt"] and t2["_dt"]:
                    diff_days = abs((t1["_dt"] - t2["_dt"]).days)
                    if diff_days <= cfg["duplicate_window_days"]:
                        alerts.append(_build_alert(
                            rule_code="DUPLICATE_CANDIDATE",
                            title="Possible Duplicate Transaction Requires Review",
                            description=f"Two identical payments of ₹{t1['_amt']:,.2f} to {t1.get('merchant')} were recorded {diff_days} day(s) apart ({t1.get('date')} and {t2.get('date')}).",
                            detected_amount=t1["_amt"] * 2,
                            previous_amount=t1["_amt"],
                            deviation_percentage=100.0,
                            affected_category=t1.get("category"),
                            affected_merchant=t1.get("merchant"),
                            severity="warning",
                            suggested_action="Check your bank statement or vendor account to confirm if this was an intentional recurring charge or an accidental double payment.",
                            supporting_tx_ids=[t1["_id_str"], t2["_id_str"]],
                            detection_date=today_str,
                        ))

    # -------------------------------------------------------------
    # 3. REPEATED TRANSACTIONS TO SAME MERCHANT IN SHORT WINDOW (<= 48h)
    # -------------------------------------------------------------
    dated_expenses = [t for t in expense_txns if t["_dt"]]
    dated_expenses.sort(key=lambda x: x["_dt"])
    merchant_clusters: Dict[str, List[Dict[str, Any]]] = {}
    for tx in dated_expenses:
        m = str(tx.get("merchant") or "").strip().lower()
        if m:
            if m not in merchant_clusters:
                merchant_clusters[m] = []
            merchant_clusters[m].append(tx)

    for m_key, tx_list in merchant_clusters.items():
        if len(tx_list) >= cfg["rapid_merchant_count"]:
            for idx in range(len(tx_list) - cfg["rapid_merchant_count"] + 1):
                window = tx_list[idx : idx + cfg["rapid_merchant_count"]]
                time_span = (window[-1]["_dt"] - window[0]["_dt"]).total_seconds() / 3600.0  # in hours
                if time_span <= 48:
                    tot_cluster = sum(t["_amt"] for t in window)
                    m_display = window[0].get("merchant", m_key)
                    alerts.append(_build_alert(
                        rule_code="RAPID_MERCHANT_TX",
                        title=f"High Frequency Payments to {m_display}",
                        description=f"{len(window)} transactions totaling ₹{tot_cluster:,.2f} occurred within {int(time_span)} hours to {m_display}.",
                        detected_amount=tot_cluster,
                        previous_amount=None,
                        deviation_percentage=None,
                        affected_category=window[0].get("category"),
                        affected_merchant=m_display,
                        severity="info",
                        suggested_action="Review frequent transactions with this vendor to ensure accurate batch billing.",
                        supporting_tx_ids=[w["_id_str"] for w in window],
                        detection_date=today_str,
                    ))
                    break

    # -------------------------------------------------------------
    # 4. UNUSUALLY HIGH CASH WITHDRAWALS
    # -------------------------------------------------------------
    cash_keywords = ["atm", "cash withdrawal", "self withdrawal", "cash wdl", "atm wdl"]
    for tx in expense_txns:
        m = str(tx.get("merchant") or "").lower()
        c = str(tx.get("category") or "").lower()
        if any(k in m for k in cash_keywords) or any(k in c for k in cash_keywords):
            if tx["_amt"] >= cfg["cash_high_threshold"]:
                alerts.append(_build_alert(
                    rule_code="HIGH_CASH_WITHDRAWAL",
                    title="Significant Cash Withdrawal Requires Petty Cash Tracking",
                    description=f"A cash withdrawal of ₹{tx['_amt']:,.2f} was recorded on {tx.get('date')}.",
                    detected_amount=tx["_amt"],
                    previous_amount=None,
                    deviation_percentage=None,
                    affected_category="Cash/ATM",
                    affected_merchant=tx.get("merchant"),
                    severity="warning",
                    suggested_action="Log corresponding petty cash vouchers or expense receipts to ensure valid tax deductions.",
                    supporting_tx_ids=[tx["_id_str"]],
                    detection_date=tx.get("date", today_str),
                ))

    # -------------------------------------------------------------
    # 5. USER-DEFINED CATEGORY BUDGETS EXCEEDED / APPROACHING
    # -------------------------------------------------------------
    if budgets:
        # Aggregate current month spending by category
        cur_month_key = datetime.now().strftime("%Y-%m")
        cur_month_expenses = [t for t in expense_txns if t["_dt"] and t["_dt"].strftime("%Y-%m") == cur_month_key]
        cat_spending: Dict[str, float] = {}
        for t in cur_month_expenses:
            cat = str(t.get("category") or "Other").strip()
            cat_spending[cat] = cat_spending.get(cat, 0.0) + t["_amt"]

        for b in budgets:
            b_cat = str(b.get("category") or "").strip()
            limit = safe_parse_amount(b.get("monthly_limit"))
            if limit <= 0:
                continue

            spent = cat_spending.get(b_cat, 0.0)
            utilization = (spent / limit) * 100.0

            if utilization >= 100.0:
                alerts.append(_build_alert(
                    rule_code=f"BUDGET_OVERRUN_{b_cat.upper()}",
                    title=f"Category Budget Exceeded: {b_cat}",
                    description=f"You have spent ₹{spent:,.2f} on {b_cat}, exceeding your monthly limit of ₹{limit:,.2f} (Utilization: {utilization:.1f}%).",
                    detected_amount=spent,
                    previous_amount=limit,
                    deviation_percentage=round(utilization - 100.0, 1),
                    affected_category=b_cat,
                    affected_merchant=None,
                    severity="critical",
                    suggested_action="Hold non-essential purchases in this category or adjust your budget allocation.",
                    supporting_tx_ids=[],
                    detection_date=today_str,
                ))
            elif utilization >= 90.0:
                alerts.append(_build_alert(
                    rule_code=f"BUDGET_WARNING_90_{b_cat.upper()}",
                    title=f"Budget Alert (90% Reached): {b_cat}",
                    description=f"Spending on {b_cat} has reached ₹{spent:,.2f} ({utilization:.1f}% of ₹{limit:,.2f} budget).",
                    detected_amount=spent,
                    previous_amount=limit,
                    deviation_percentage=round(utilization, 1),
                    affected_category=b_cat,
                    affected_merchant=None,
                    severity="warning",
                    suggested_action="Slow down spending in this category for the remainder of the month.",
                    supporting_tx_ids=[],
                    detection_date=today_str,
                ))
            elif utilization >= 70.0 and b.get("alert_on_70", False):
                alerts.append(_build_alert(
                    rule_code=f"BUDGET_INFO_70_{b_cat.upper()}",
                    title=f"Budget Notice (70% Utilized): {b_cat}",
                    description=f"You have used {utilization:.1f}% of your monthly budget for {b_cat} (₹{spent:,.2f} of ₹{limit:,.2f}).",
                    detected_amount=spent,
                    previous_amount=limit,
                    deviation_percentage=round(utilization, 1),
                    affected_category=b_cat,
                    affected_merchant=None,
                    severity="info",
                    suggested_action="Track upcoming expenses to avoid exceeding the monthly ceiling.",
                    supporting_tx_ids=[],
                    detection_date=today_str,
                ))

    # -------------------------------------------------------------
    # 6. UNEXPECTED INCREASE IN RECURRING PAYMENTS
    # -------------------------------------------------------------
    if recurring_payments:
        for rec in recurring_payments:
            avg_amt = safe_parse_amount(rec.get("average_amount"))
            last_amt = safe_parse_amount(rec.get("last_amount") or rec.get("amount"))
            if avg_amt > 0 and last_amt > 0:
                spike_pct = ((last_amt - avg_amt) / avg_amt) * 100.0
                if spike_pct >= 10.0:
                    m = rec.get("merchant", "Recurring Vendor")
                    alerts.append(_build_alert(
                        rule_code="RECURRING_SPIKE",
                        title=f"Recurring Payment Increase: {m}",
                        description=f"Your recurring charge for {m} increased to ₹{last_amt:,.2f} (+{spike_pct:.1f}% vs baseline ₹{avg_amt:,.2f}).",
                        detected_amount=last_amt,
                        previous_amount=avg_amt,
                        deviation_percentage=round(spike_pct, 1),
                        affected_category=rec.get("category", "Subscriptions"),
                        affected_merchant=m,
                        severity="warning",
                        suggested_action="Verify if the vendor has increased subscription rates, added taxes, or applied extra usage fees.",
                        supporting_tx_ids=[],
                        detection_date=today_str,
                    ))

    # -------------------------------------------------------------
    # 7. MONTH-OVER-MONTH CATEGORY SPIKES
    # -------------------------------------------------------------
    # Group by calendar month
    monthly_cat_spend: Dict[str, Dict[str, float]] = {}
    for t in expense_txns:
        if t["_dt"]:
            m_key = t["_dt"].strftime("%Y-%m")
            cat = str(t.get("category") or "Other").strip()
            if m_key not in monthly_cat_spend:
                monthly_cat_spend[m_key] = {}
            monthly_cat_spend[m_key][cat] = monthly_cat_spend[m_key].get(cat, 0.0) + t["_amt"]

    months_sorted = sorted(list(monthly_cat_spend.keys()))
    if len(months_sorted) >= 2:
        curr_m = months_sorted[-1]
        prev_m = months_sorted[-2]
        curr_cats = monthly_cat_spend[curr_m]
        prev_cats = monthly_cat_spend[prev_m]

        for cat, curr_val in curr_cats.items():
            prev_val = prev_cats.get(cat, 0.0)
            if prev_val > 0:
                pct_increase = ((curr_val - prev_val) / prev_val) * 100.0
                abs_increase = curr_val - prev_val
                if pct_increase >= cfg["cat_spike_percentage"] and abs_increase >= cfg["cat_spike_min_amount"]:
                    alerts.append(_build_alert(
                        rule_code=f"CATEGORY_SPIKE_{cat.upper()}",
                        title=f"Spike in {cat} Expenditure",
                        description=f"Spending in {cat} increased by {pct_increase:.1f}% (+₹{abs_increase:,.2f}) compared with {prev_m}.",
                        detected_amount=curr_val,
                        previous_amount=prev_val,
                        deviation_percentage=round(pct_increase, 1),
                        affected_category=cat,
                        affected_merchant=None,
                        severity="warning",
                        suggested_action=f"Review transaction line items in {cat} to determine if this increase was planned or anomalous.",
                        supporting_tx_ids=[],
                        detection_date=today_str,
                    ))

    # Deduplicate alerts by unique rule_code + affected entity
    unique_alerts = []
    seen_keys = set()
    for a in alerts:
        key = (a["rule_code"], a.get("affected_category"), a.get("affected_merchant"), str(a.get("supporting_tx_ids")))
        if key not in seen_keys:
            seen_keys.add(key)
            unique_alerts.append(a)

    return unique_alerts


def _build_alert(
    rule_code: str,
    title: str,
    description: str,
    detected_amount: Optional[float],
    previous_amount: Optional[float],
    deviation_percentage: Optional[float],
    affected_category: Optional[str],
    affected_merchant: Optional[str],
    severity: str,
    suggested_action: str,
    supporting_tx_ids: List[str],
    detection_date: str,
) -> Dict[str, Any]:
    """Helper to structure and generate unique deterministic alert ID."""
    raw_hash_input = f"{rule_code}:{affected_category}:{affected_merchant}:{detected_amount}:{detection_date}"
    alert_id = "alt_" + hashlib.sha256(raw_hash_input.encode("utf-8")).hexdigest()[:12]

    return {
        "alert_id": alert_id,
        "rule_code": rule_code,
        "title": title,
        "description": description,
        "detected_amount": round(detected_amount, 2) if detected_amount is not None else None,
        "previous_amount": round(previous_amount, 2) if previous_amount is not None else None,
        "deviation_percentage": round(deviation_percentage, 1) if deviation_percentage is not None else None,
        "affected_category": affected_category,
        "affected_merchant": affected_merchant,
        "severity": severity,  # "info" | "warning" | "critical"
        "suggested_action": suggested_action,
        "supporting_tx_ids": supporting_tx_ids,
        "detection_date": detection_date,
        "created_at": datetime.now().isoformat(),
        "status": "active",
    }

