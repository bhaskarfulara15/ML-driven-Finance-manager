"""Phase 5 & 6 tests: Income CRUD, Expense CRUD, ML categorization hook, Transactions, and Budgets."""

from datetime import date
from decimal import Decimal
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app import create_app


class TestFinanceModulesPhase5And6(unittest.TestCase):
    """Verify Income, Expense, Unified Transactions, and Budget Management APIs."""

    def setUp(self):
        self.app = create_app("testing")
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = 10

    def test_unauthenticated_access_blocked(self):
        anon = self.app.test_client()
        for method, path in [
            ("GET", "/api/income"),
            ("POST", "/api/income"),
            ("GET", "/api/expenses"),
            ("POST", "/api/expenses"),
            ("GET", "/api/transactions"),
            ("GET", "/api/budgets"),
            ("POST", "/api/budgets"),
        ]:
            res = anon.open(path, method=method, json={})
            self.assertEqual(res.status_code, 401)

    @patch("backend.services.income_service.income_model.find_income_by_id")
    @patch("backend.services.income_service.income_model.create_income", return_value=101)
    @patch("backend.services.income_service.income_model.get_category_id_by_name", return_value=11)
    def test_income_create_and_validation(self, _mock_cat, mock_create, mock_find):
        mock_find.return_value = {
            "income_id": 101,
            "user_id": 10,
            "source": "Salary",
            "amount": Decimal("45000.00"),
            "income_date": date(2026, 12, 1),
            "description": "December salary",
        }
        res = self.client.post(
            "/api/income",
            json={
                "source": "Salary",
                "amount": 45000,
                "income_date": "2026-12-01",
                "description": "December salary",
            },
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.get_json()["data"]["income"]["income_id"], 101)
        mock_create.assert_called_once()

        bad = self.client.post(
            "/api/income",
            json={"source": "InvalidSource", "amount": -50, "income_date": "2026-12-01"},
        )
        self.assertEqual(bad.status_code, 400)

    @patch("backend.services.income_service.income_model.delete_income", return_value=0)
    def test_income_delete_non_owned_returns_404(self, _mock_del):
        res = self.client.delete("/api/income/999")
        self.assertEqual(res.status_code, 404)

    @patch("backend.services.expense_service.expense_model.find_expense_by_id")
    @patch("backend.services.expense_service.expense_model.create_expense", return_value=201)
    @patch("backend.services.expense_service.income_model.get_category_id_by_name", return_value=1)
    def test_expense_create_auto_categorization_and_manual_correction(
        self, _mock_cat, mock_create, mock_find
    ):
        mock_find.return_value = {
            "expense_id": 201,
            "user_id": 10,
            "description": "Swiggy lunch",
            "amount": Decimal("450.00"),
            "expense_date": date(2026, 12, 10),
            "category_name": "Food",
            "payment_method": "UPI",
            "predicted_category": "Food",
            "prediction_confidence": Decimal("0.9200"),
            "is_auto_categorized": True,
            "is_manually_corrected": False,
        }
        res = self.client.post(
            "/api/expenses",
            json={
                "description": "Swiggy lunch",
                "amount": 450,
                "expense_date": "2026-12-10",
                "payment_method": "UPI",
            },
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.get_json()["data"]["expense"]["category_name"], "Food")

        # Now test manual override when user corrects predicted category
        mock_find.return_value["category_name"] = "Entertainment"
        mock_find.return_value["is_manually_corrected"] = True
        mock_find.return_value["is_auto_categorized"] = False
        res2 = self.client.post(
            "/api/expenses",
            json={
                "description": "Swiggy party event",
                "amount": 450,
                "expense_date": "2026-12-10",
                "category_name": "Entertainment",
                "predicted_category": "Food",
                "prediction_confidence": 0.75,
                "payment_method": "UPI",
            },
        )
        self.assertEqual(res2.status_code, 201)
        self.assertTrue(mock_create.call_args.kwargs["is_manually_corrected"])

    @patch("backend.services.expense_service.expense_model.list_expenses")
    @patch("backend.services.expense_service.income_model.list_income")
    def test_unified_transactions_merges_and_sorts(self, mock_inc, mock_exp):
        mock_inc.return_value = [
            {
                "income_id": 1,
                "source": "Salary",
                "amount": Decimal("50000.00"),
                "income_date": date(2026, 12, 1),
                "description": "Dec salary",
            }
        ]
        mock_exp.return_value = [
            {
                "expense_id": 2,
                "description": "Uber ride",
                "category_name": "Transport",
                "amount": Decimal("250.00"),
                "expense_date": date(2026, 12, 5),
                "payment_method": "UPI",
                "notes": None,
                "is_auto_categorized": True,
                "is_manually_corrected": False,
            }
        ]
        res = self.client.get("/api/transactions")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertEqual(data["count"], 2)
        self.assertEqual(data["transactions"][0]["type"], "expense")  # More recent date first
        self.assertEqual(data["total_income"], 50000.0)
        self.assertEqual(data["total_expenses"], 250.0)

    @patch("backend.services.budget_service.budget_model.update_budget_alert_flags")
    @patch("backend.services.budget_service.budget_model.list_budgets_with_spending")
    def test_budget_utilization_alerts_at_75_90_100(self, mock_list, mock_sync_flags):
        mock_list.return_value = [
            {
                "budget_id": 1,
                "user_id": 10,
                "category_id": 1,
                "category_name": "Food",
                "budget_month": "2026-12",
                "budget_amount": Decimal("5000.00"),
                "amount_spent": Decimal("4600.00"),
                "alert_75_sent": False,
                "alert_90_sent": False,
                "alert_100_sent": False,
            },
            {
                "budget_id": 2,
                "user_id": 10,
                "category_id": None,
                "category_name": "Overall",
                "budget_month": "2026-12",
                "budget_amount": Decimal("20000.00"),
                "amount_spent": Decimal("21000.00"),
                "alert_75_sent": False,
                "alert_90_sent": False,
                "alert_100_sent": False,
            },
        ]
        res = self.client.get("/api/budgets?month=2026-12")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertEqual(len(data["alerts"]), 2)
        self.assertEqual(data["budgets"][0]["alert_level"], "90")
        self.assertEqual(data["budgets"][1]["alert_level"], "100")
        self.assertTrue(data["budgets"][1]["is_exceeded"])
        self.assertEqual(mock_sync_flags.call_count, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
