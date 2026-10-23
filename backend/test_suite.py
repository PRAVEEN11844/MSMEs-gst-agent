import sys
import os
import unittest
from unittest.mock import MagicMock, patch
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, '.')

import main
from main import app, AskRequest, parse_amount, retrieve_relevant_transactions, try_compute_directly
from fastapi.testclient import TestClient

client = TestClient(app)

class TestRAGPipeline(unittest.TestCase):
    def setUp(self):
        self.sample_txns = [
            {'merchant': 'Amazon', 'amount': '₹2,499', 'date': 'Feb 10, 2026', 'category': 'Shopping', 'status': 'verified'},
            {'merchant': 'Swiggy', 'amount': '₹450', 'date': 'Feb 11, 2026', 'category': 'Food & Dining', 'status': 'verified'},
            {'merchant': 'Amazon', 'amount': '₹1,200', 'date': 'Feb 12, 2026', 'category': 'Shopping', 'status': 'verified'},
            {'merchant': 'Uber', 'amount': '₹350', 'date': 'Feb 13, 2026', 'category': 'Transport', 'status': 'verified'},
        ]
        self.sample_gst = [
            {
                'invoice_number': 'INV-001',
                'supplier_name': 'Supplier A',
                'total_amount': 5000.0,
                'cgst': 450.0,
                'sgst': 450.0,
                'igst': 0.0,
                'invoice_date': '2026-02-10',
            },
            {
                'invoice_number': 'INV-002',
                'supplier_name': 'Supplier B',
                'total_amount': 3000.0,
                'cgst': 0.0,
                'sgst': 0.0,
                'igst': 540.0,
                'invoice_date': '2026-02-12',
            }
        ]

    # Test 1: Both collections genuinely empty
    def test_1_genuinely_empty(self):
        with patch.object(main, 'transactions_collection') as mock_tx, \
             patch.object(main, 'gst_invoices_collection') as mock_gst:
            mock_tx.find.return_value = []
            mock_gst.find.return_value = []
            res = client.post("/api/ask", json={"question": "How much did I spend in total?"})
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertIn("No transactions or GST invoices have been uploaded yet", data["answer"])

    # Test 2: Transactions present and GST invoices absent
    def test_2_transactions_present_gst_absent(self):
        with patch.object(main, 'transactions_collection') as mock_tx, \
             patch.object(main, 'gst_invoices_collection') as mock_gst:
            mock_tx.find.return_value = self.sample_txns
            mock_gst.find.return_value = []
            res = client.post("/api/ask", json={"question": "How much did I spend in total?"})
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertIn("total spending", data["answer"].lower())
            self.assertIn("4,499", data["answer"])

    # Test 3: GST invoices present and transactions absent
    def test_3_gst_present_transactions_absent(self):
        with patch.object(main, 'transactions_collection') as mock_tx, \
             patch.object(main, 'gst_invoices_collection') as mock_gst:
            mock_tx.find.return_value = []
            mock_gst.find.return_value = self.sample_gst
            res = client.post("/api/ask", json={"question": "What is my total GST liability?"})
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertIn("gst liability", data["answer"].lower())

    # Test 4: Both collections populated
    def test_4_both_populated(self):
        with patch.object(main, 'transactions_collection') as mock_tx, \
             patch.object(main, 'gst_invoices_collection') as mock_gst:
            mock_tx.find.return_value = self.sample_txns
            mock_gst.find.return_value = self.sample_gst
            # Tx query
            res1 = client.post("/api/ask", json={"question": "How much did I spend in total?"})
            self.assertEqual(res1.status_code, 200)
            self.assertIn("4,499", res1.json()["answer"])
            # GST query
            res2 = client.post("/api/ask", json={"question": "What is my total GST liability?"})
            self.assertEqual(res2.status_code, 200)
            self.assertIn("liability", res2.json()["answer"].lower())

    # Test 5: Database connection/query failure
    def test_5_database_failure(self):
        with patch.object(main, 'transactions_collection') as mock_tx, \
             patch.object(main, 'gst_invoices_collection') as mock_gst:
            mock_tx.find.side_effect = ServerSelectionTimeoutError("Timeout connecting to Atlas")
            mock_gst.find.side_effect = ServerSelectionTimeoutError("Timeout connecting to Atlas")
            res = client.post("/api/ask", json={"question": "How much did I spend in total?"})
            data = res.json()
            # Must NOT claim 'No transactions uploaded'
            self.assertNotIn("No transactions or GST invoices have been uploaded yet", data.get("answer", ""))
            self.assertTrue(res.status_code in [500, 503] or "error" in data.get("answer", "").lower() or "database" in data.get("answer", "").lower())

    # Test 6: Total spending question with stored transactions
    def test_6_total_spending(self):
        with patch.object(main, 'transactions_collection') as mock_tx, \
             patch.object(main, 'gst_invoices_collection') as mock_gst:
            mock_tx.find.return_value = self.sample_txns
            mock_gst.find.return_value = []
            res = client.post("/api/ask", json={"question": "How much did I spend in total?"})
            self.assertEqual(res.status_code, 200)
            self.assertIn("₹4,499", res.json()["answer"])

    # Test 7: Highest transaction question
    def test_7_highest_transaction(self):
        with patch.object(main, 'transactions_collection') as mock_tx, \
             patch.object(main, 'gst_invoices_collection') as mock_gst:
            mock_tx.find.return_value = self.sample_txns
            mock_gst.find.return_value = []
            res = client.post("/api/ask", json={"question": "What's my highest transaction?"})
            self.assertEqual(res.status_code, 200)
            self.assertIn("Amazon", res.json()["answer"])
            self.assertIn("2,499", res.json()["answer"])

    # Test 8: Transaction count question
    def test_8_transaction_count(self):
        with patch.object(main, 'transactions_collection') as mock_tx, \
             patch.object(main, 'gst_invoices_collection') as mock_gst:
            mock_tx.find.return_value = self.sample_txns
            mock_gst.find.return_value = []
            res = client.post("/api/ask", json={"question": "How many transactions do I have?"})
            self.assertEqual(res.status_code, 200)
            self.assertIn("4 transaction(s)", res.json()["answer"])

    # Test 9: GST liability question with stored GST invoices
    def test_9_gst_liability(self):
        with patch.object(main, 'transactions_collection') as mock_tx, \
             patch.object(main, 'gst_invoices_collection') as mock_gst:
            mock_tx.find.return_value = []
            mock_gst.find.return_value = self.sample_gst
            res = client.post("/api/ask", json={"question": "What is my total GST liability?"})
            self.assertEqual(res.status_code, 200)
            # Total = 450 + 450 + 540 = 1440
            self.assertIn("1,440.00", res.json()["answer"])

    # Test 10: Invalid or unexpected document fields
    def test_10_unexpected_fields(self):
        weird_txns = [
            {'merchant': None, 'amount': 1500.5, 'date': None, 'category': None},
            {'merchant': 'Shop', 'amount': '250', 'date': '2026-01-01'},
        ]
        with patch.object(main, 'transactions_collection') as mock_tx, \
             patch.object(main, 'gst_invoices_collection') as mock_gst:
            mock_tx.find.return_value = weird_txns
            mock_gst.find.return_value = []
            res = client.post("/api/ask", json={"question": "How much did I spend in total?"})
            self.assertEqual(res.status_code, 200)
            # Should not crash with TypeError or AttributeError
            self.assertIn("1,750", res.json()["answer"])

    # Test 11: Show my top merchants
    def test_11_top_merchants(self):
        with patch.object(main, 'transactions_collection') as mock_tx, \
             patch.object(main, 'gst_invoices_collection') as mock_gst:
            mock_tx.find.return_value = self.sample_txns
            mock_gst.find.return_value = []
            res = client.post("/api/ask", json={"question": "Show my top merchants."})
            self.assertEqual(res.status_code, 200)
            self.assertIn("Amazon", res.json()["answer"])
            self.assertIn("4,499", res.json()["answer"])

    # Test 12: Spending question when ONLY GST invoices are uploaded
    def test_12_spending_with_only_gst_invoices(self):
        with patch.object(main, 'transactions_collection') as mock_tx, \
             patch.object(main, 'gst_invoices_collection') as mock_gst:
            mock_tx.find.return_value = []
            mock_gst.find.return_value = self.sample_gst
            res = client.post("/api/ask", json={"question": "How much did I spend in total?"})
            self.assertEqual(res.status_code, 200)
            # Total from invoices = 5000 + 3000 = 8000
            self.assertIn("8,000", res.json()["answer"])

if __name__ == "__main__":
    unittest.main()

