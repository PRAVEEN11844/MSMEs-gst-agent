"""
Comprehensive Test Suite for FinSight Smart Financial Insights & Alerts
Tests all 18 requirements specified in Section 16.
"""

import sys
import unittest
from unittest.mock import patch, MagicMock
from datetime import datetime, date

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, ".")

import main
from fastapi.testclient import TestClient

from insights.expenditure_analyzer import (
    analyze_monthly_expenditure,
    safe_parse_amount,
    safe_parse_date,
    classify_transaction_type,
)
from insights.comparison_engine import compare_monthly_periods
from insights.anomaly_detector import detect_spending_anomalies
from insights.financial_rules import evaluate_financial_rules
from insights.budget_service import calculate_budget_utilization
from insights.report_generator import generate_monthly_financial_report

client = TestClient(main.app)


class TestFinancialInsightsSuite(unittest.TestCase):
    def setUp(self):
        self.sample_txns = [
            {"merchant": "AWS Cloud", "category": "Utilities", "amount": "₹5,000", "date": "Jan 15, 2026", "status": "verified"},
            {"merchant": "Office Depot", "category": "Office Supplies", "amount": "₹3,500", "date": "Jan 20, 2026", "status": "verified"},
            {"merchant": "AWS Cloud", "category": "Utilities", "amount": "₹6,800", "date": "Feb 14, 2026", "status": "verified"},
            {"merchant": "Office Depot", "category": "Office Supplies", "amount": "₹4,200", "date": "Feb 18, 2026", "status": "verified"},
            {"merchant": "Uber Business", "category": "Transport", "amount": "₹1,500", "date": "Feb 22, 2026", "status": "verified"},
            # March transactions
            {"merchant": "AWS Cloud", "category": "Utilities", "amount": "₹8,500", "date": "Mar 05, 2026", "status": "verified"},
            {"merchant": "Machinery Giant", "category": "Equipment", "amount": "₹45,000", "date": "Mar 10, 2026", "status": "verified"}, # Large transaction
            {"merchant": "Vendor Duplicate", "category": "Supplies", "amount": "₹2,200", "date": "Mar 12, 2026", "status": "verified"},
            {"merchant": "Vendor Duplicate", "category": "Supplies", "amount": "₹2,200", "date": "Mar 13, 2026", "status": "verified"}, # Duplicate
            # Income
            {"merchant": "Client Retainer", "category": "Income", "amount": "₹90,000", "date": "Mar 01, 2026", "status": "verified"},
        ]

        self.sample_budgets = [
            {"category": "Utilities", "monthly_limit": 7000.0, "month": "2026-03", "alert_thresholds": [70, 90, 100]},
            {"category": "Office Supplies", "monthly_limit": 5000.0, "month": "2026-03", "alert_thresholds": [70, 90, 100]},
        ]

        self.sample_gst = [
            {
                "gstin": "27CORPP3939NZZQ",
                "invoice_number": "INV-2026-001",
                "invoice_date": "2026-03-05",
                "taxable_value": 10000.0,
                "cgst": 900.0,
                "sgst": 900.0,
                "igst": 0.0,
                "total_amount": 11800.0,
                "tax_warning": False,
                "fallback_used": False,
                "gstin_valid": True,
            },
            {
                "gstin": "27INVALID",
                "invoice_number": "INV-2026-002",
                "invoice_date": "2026-03-10",
                "taxable_value": 5000.0,
                "cgst": 500.0,
                "sgst": 500.0,
                "igst": 0.0,
                "total_amount": 6200.0,
                "tax_warning": True, # Mismatch warning
                "fallback_used": True,
                "gstin_valid": False,
            }
        ]

    # Req 1: Monthly expenditure calculation
    def test_01_monthly_expenditure_calculation(self):
        res = analyze_monthly_expenditure(self.sample_txns, selected_month="2026-01")
        self.assertEqual(res["data_status"], "ok")
        cur = res["current"]
        # Jan expenses: 5000 + 3500 = 8500
        self.assertEqual(cur["total_expenditure"], 8500.0)
        self.assertEqual(cur["transaction_count"], 2)
        self.assertEqual(len(cur["top_categories"]), 2)

    # Req 2: Month-over-month comparison
    def test_02_month_over_month_comparison(self):
        res = analyze_monthly_expenditure(self.sample_txns, selected_month="2026-02")
        comp = res["comparison"]
        self.assertIsNotNone(comp)
        # Jan was 8500, Feb is 6800 + 4200 + 1500 = 12500
        self.assertEqual(comp["previous_expenditure"], 8500.0)
        self.assertEqual(comp["current_expenditure"], 12500.0)
        self.assertEqual(comp["absolute_difference"], 4000.0)
        self.assertAlmostEqual(comp["percentage_change"], 47.1, places=1)
        self.assertEqual(comp["direction"], "increased")
        self.assertIn("AWS Cloud", str(comp["largest_increase_category"]) + str(comp["largest_increase_merchant"]))

    # Req 3: Incomplete current-month comparison
    def test_03_incomplete_current_month_comparison(self):
        current_m = datetime.now().strftime("%Y-%m")
        ongoing_txns = [
            {"merchant": "Vendor A", "category": "Sales", "amount": "₹2,000", "date": datetime.now().strftime("%b 02, %Y")},
        ]
        res = compare_monthly_periods(ongoing_txns, target_month=current_m)
        self.assertEqual(res["status"], "ok")
        self.assertTrue("comparisons" in res)

    # Req 4: Zero previous-month expenditure
    def test_04_zero_previous_month_expenditure(self):
        txns_with_zero_base = [
            {"merchant": "Vendor A", "category": "Other", "amount": "₹5,000", "date": "Feb 10, 2026"}
        ]
        # Comparing with a non-existent or 0 previous month
        res = compare_monthly_periods(txns_with_zero_base, target_month="2026-02")
        self.assertEqual(res["status"], "ok")
        # No division by zero crash

    # Req 5: Missing transaction dates
    def test_05_missing_transaction_dates(self):
        bad_txns = [
            {"merchant": "Bad Date Shop", "category": "Other", "amount": "₹1,000", "date": ""},
            {"merchant": "None Date Shop", "category": "Other", "amount": "₹2,000", "date": None},
        ]
        res = analyze_monthly_expenditure(bad_txns)
        self.assertEqual(res["data_status"], "unparseable_dates")
        self.assertEqual(res["current"]["total_expenditure"], 0.0)

    # Req 6: Missing categories
    def test_06_missing_categories(self):
        no_cat_txns = [
            {"merchant": "Store A", "category": None, "amount": "₹1,500", "date": "Jan 10, 2026"},
            {"merchant": "Store B", "category": "", "amount": "₹2,500", "date": "Jan 12, 2026"},
        ]
        res = analyze_monthly_expenditure(no_cat_txns, selected_month="2026-01")
        self.assertEqual(res["current"]["total_expenditure"], 4000.0)
        # Should gracefully bucket under "Uncategorized"
        cats = [c["category"] for c in res["current"]["top_categories"]]
        self.assertIn("Uncategorized", cats)

    # Req 7: Large transaction detection
    def test_07_large_transaction_detection(self):
        alerts = detect_spending_anomalies(self.sample_txns)
        large_alerts = [a for a in alerts if a["rule_code"] == "LARGE_TX"]
        self.assertTrue(len(large_alerts) >= 1)
        self.assertIn("Machinery Giant", large_alerts[0]["description"])
        self.assertEqual(large_alerts[0]["detected_amount"], 45000.0)

    # Req 8: Category budget thresholds
    def test_08_category_budget_thresholds(self):
        # In March, AWS Utilities is 8500 vs budget 7000 (121.4% -> exceeded)
        util_res = calculate_budget_utilization(self.sample_txns, month="2026-03", budgets=self.sample_budgets)
        self.assertEqual(util_res["budgets_count"], 2)
        exceeded = [b for b in util_res["items"] if b["status"] == "exceeded"]
        self.assertEqual(len(exceeded), 1)
        self.assertEqual(exceeded[0]["category"], "Utilities")

    # Req 9: Duplicate-looking transactions
    def test_09_duplicate_looking_transactions(self):
        alerts = detect_spending_anomalies(self.sample_txns)
        dup_alerts = [a for a in alerts if a["rule_code"] == "DUPLICATE_CANDIDATE"]
        self.assertTrue(len(dup_alerts) >= 1)
        self.assertIn("Vendor Duplicate", dup_alerts[0]["description"])

    # Req 10: Alert deduplication
    def test_10_alert_deduplication(self):
        alerts_1 = detect_spending_anomalies(self.sample_txns)
        alerts_2 = detect_spending_anomalies(self.sample_txns)
        # IDs must be deterministic and identical
        ids_1 = [a["alert_id"] for a in alerts_1]
        ids_2 = [a["alert_id"] for a in alerts_2]
        self.assertEqual(ids_1, ids_2)
        self.assertEqual(len(set(ids_1)), len(ids_1))

    # Req 11: Notification read/unread behavior
    def test_11_notification_endpoints(self):
        with patch("insights.notification_service.notifications_collection") as mock_notif:
            mock_notif.find.return_value.sort.return_value.limit.return_value = [
                {"_id": "6ae0001", "title": "Test Alert", "read": False, "created_at": "2026-03-01T10:00:00"}
            ]
            res = client.get("/api/notifications?unread_only=true")
            self.assertEqual(res.status_code, 200)
            data = res.json()["data"]
            self.assertEqual(data["count"], 1)

    # Req 12: Monthly report calculations
    def test_12_monthly_report_calculations(self):
        report = generate_monthly_financial_report(
            transactions=self.sample_txns,
            month="2026-03",
            gst_invoices=self.sample_gst,
            budgets=self.sample_budgets,
            use_ai_synthesis=False,
        )
        self.assertEqual(report["month"], "2026-03")
        self.assertIn("total_expenditure", report["metrics"])
        self.assertTrue(len(report["actionable_suggestions"]) > 0)
        self.assertTrue(report["health_score"] <= 100)

    # Req 13: Empty database
    def test_13_empty_database(self):
        res = analyze_monthly_expenditure([])
        self.assertEqual(res["data_status"], "empty")
        self.assertEqual(res["current"]["total_expenditure"], 0.0)

    # Req 14: Database failures
    def test_14_database_failures(self):
        with patch("insights_routes.transactions_collection") as mock_tx:
            mock_tx.find.side_effect = Exception("Mongo Cluster Unreachable")
            res = client.get("/api/insights/monthly")
            # Should not crash the server
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["data"]["data_status"], "empty")

    # Req 15: Existing GST workflow regression
    def test_15_existing_gst_workflow_regression(self):
        # Ensure /api/gst/invoices endpoint still works cleanly
        with patch("gst_routes.gst_invoices_collection") as mock_gst:
            mock_gst.find.return_value = []
            res = client.get("/api/gst/invoices")
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.json()["success"])

    # Req 16: Existing Telegram bot regression
    def test_16_existing_telegram_bot_regression(self):
        from telegram_bot import create_bot_app
        # Bot app creation must succeed with or without token
        app = create_bot_app()
        # Non-crashing behavior

    # Req 17: Existing AI RAG workflow regression
    def test_17_existing_ai_rag_workflow_regression(self):
        with patch.object(main, "transactions_collection") as mock_tx, \
             patch.object(main, "gst_invoices_collection") as mock_gst:
            mock_tx.find.return_value = self.sample_txns
            mock_gst.find.return_value = []
            res = client.post("/api/ask", json={"question": "How much did I spend in total?"})
            self.assertEqual(res.status_code, 200)
            self.assertIn("answer", res.json())

    # Req 18: Existing transaction upload regression
    def test_18_existing_transaction_upload_regression(self):
        # Empty file guard
        res = client.post("/api/analyze", files={"file": ("test.png", b"", "image/png")})
        self.assertEqual(res.status_code, 400)
        self.assertIn("Empty file", res.json()["error"])


if __name__ == "__main__":
    unittest.main()
