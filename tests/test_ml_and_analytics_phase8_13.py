"""Phases 8-14 tests: All 3 ML models, Recommendations, Dashboard, Analytics, and Strict Exclusions."""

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
from ml.prediction.category_prediction import predict_expense_category
from ml.prediction.expense_prediction import predict_next_month_expense
from ml.prediction.spending_analysis import analyze_user_spending_behavior


class TestMLAndAnalyticsPhases8To14(unittest.TestCase):
    """Verify real Scikit-learn inference, recommendation rules, analytics, and strict restrictions."""

    def setUp(self):
        self.app = create_app("testing")
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = 10

    def test_random_forest_real_predictions(self):
        food = predict_expense_category("Swiggy food order", 450)
        self.assertTrue(food["model_available"])
        self.assertEqual(food["predicted_category"], "Food")
        self.assertGreater(food["confidence"], 0.45)

        transport = predict_expense_category("Uber cab ride to office", 280)
        self.assertEqual(transport["predicted_category"], "Transport")

        shopping = predict_expense_category("Amazon online electronics shopping", 2499)
        self.assertEqual(shopping["predicted_category"], "Shopping")

    def test_linear_regression_insufficient_history_and_forecast(self):
        # Insufficient (< 3 months) must NOT invent a prediction
        short_history = [
            {"expense_date": date(2026, 11, 5), "amount": Decimal("12000.00")},
            {"expense_date": date(2026, 12, 5), "amount": Decimal("13500.00")},
        ]
        insufficient = predict_next_month_expense(short_history)
        self.assertFalse(insufficient["has_sufficient_data"])
        self.assertIsNone(insufficient["predicted_amount"])
        self.assertIn("at least 3", insufficient["message"].lower())

        # Sufficient (>= 3 months) produces an estimate based on real trend
        history = [
            {"expense_date": date(2026, 1, 10), "amount": Decimal("15000.00")},
            {"expense_date": date(2026, 2, 10), "amount": Decimal("16000.00")},
            {"expense_date": date(2026, 3, 10), "amount": Decimal("17000.00")},
            {"expense_date": date(2026, 4, 10), "amount": Decimal("18000.00")},
        ]
        forecast = predict_next_month_expense(history)
        self.assertTrue(forecast["has_sufficient_data"])
        self.assertTrue(forecast["is_estimate"])
        self.assertEqual(forecast["target_month"], "2026-05")
        self.assertAlmostEqual(forecast["predicted_amount"], 19000.0, delta=50.0)
        self.assertIn("r2_score", forecast["metrics"])

    def test_kmeans_insufficient_data_and_dynamic_clustering(self):
        few = [{"amount": 200, "category_name": "Food"}]
        res_insufficient = analyze_user_spending_behavior(40000, few)
        self.assertFalse(res_insufficient["has_sufficient_data"])
        self.assertIsNone(res_insufficient["cluster_id"])

        low_spender_expenses = [
            {"amount": 1200, "category_name": "Food"},
            {"amount": 800, "category_name": "Transport"},
            {"amount": 1500, "category_name": "Bills"},
            {"amount": 500, "category_name": "Education"},
            {"amount": 8000, "category_name": "Rent"},
        ]
        res_low = analyze_user_spending_behavior(55000, low_spender_expenses)
        self.assertTrue(res_low["has_sufficient_data"])
        self.assertIn("Profile", res_low["spending_profile"])
        self.assertEqual(res_low["spending_profile"], "Low Spending Profile")

    @patch("backend.services.analytics_service.ml_model.sync_recommendations")
    @patch("backend.services.recommendation_service.ml_model.sync_recommendations")
    @patch("backend.services.recommendation_service.ml_model.list_recommendations")
    @patch("backend.services.analytics_service.ml_model.save_prediction")
    @patch("backend.services.analytics_service.budget_model.list_budgets_with_spending")
    @patch("backend.services.recommendation_service.budget_model.list_budgets_with_spending")
    @patch("backend.services.analytics_service.expense_model.list_expenses")
    @patch("backend.services.recommendation_service.expense_model.list_expenses")
    @patch("backend.services.analytics_service.income_model.list_income")
    @patch("backend.services.recommendation_service.income_model.list_income")
    @patch("backend.services.analytics_service.user_model.get_user_preferences")
    @patch("backend.services.recommendation_service.user_model.get_user_preferences")
    def test_dashboard_and_recommendations_api(
        self,
        mock_prefs_rec,
        mock_prefs_ana,
        mock_inc_rec,
        mock_inc_ana,
        mock_exp_rec,
        mock_exp_ana,
        mock_bud_rec,
        mock_bud_ana,
        _mock_save_pred,
        mock_list_recs,
        _mock_sync_rec,
        _mock_sync_ana,
    ):
        prefs = {"currency_symbol": "₹", "monthly_savings_goal": Decimal("10000.00")}
        mock_prefs_rec.return_value = prefs
        mock_prefs_ana.return_value = prefs

        incomes = [
            {"income_id": 1, "source": "Salary", "amount": Decimal("50000.00"), "income_date": date(2026, 10, 1)},
            {"income_id": 2, "source": "Salary", "amount": Decimal("50000.00"), "income_date": date(2026, 11, 1)},
            {"income_id": 3, "source": "Salary", "amount": Decimal("50000.00"), "income_date": date(2026, 12, 1)},
        ]
        expenses = [
            {"expense_id": 1, "description": "Oct groceries", "amount": Decimal("15000.00"), "expense_date": date(2026, 10, 10), "category_name": "Food", "payment_method": "UPI", "is_auto_categorized": True, "is_manually_corrected": False, "prediction_confidence": Decimal("0.91")},
            {"expense_id": 2, "description": "Nov shopping", "amount": Decimal("18000.00"), "expense_date": date(2026, 11, 12), "category_name": "Shopping", "payment_method": "Credit Card", "is_auto_categorized": True, "is_manually_corrected": False, "prediction_confidence": Decimal("0.88")},
            {"expense_id": 3, "description": "Dec rent", "amount": Decimal("12000.00"), "expense_date": date(2026, 12, 2), "category_name": "Rent", "payment_method": "UPI", "is_auto_categorized": True, "is_manually_corrected": False, "prediction_confidence": Decimal("0.95")},
            {"expense_id": 4, "description": "Dec food", "amount": Decimal("9000.00"), "expense_date": date(2026, 12, 8), "category_name": "Food", "payment_method": "UPI", "is_auto_categorized": True, "is_manually_corrected": False, "prediction_confidence": Decimal("0.93")},
        ]
        budgets = [
            {"budget_id": 1, "category_id": 1, "category_name": "Food", "budget_month": "2026-12", "budget_amount": Decimal("10000.00"), "amount_spent": Decimal("9000.00")},
        ]
        mock_inc_rec.return_value = incomes
        mock_inc_ana.return_value = incomes
        mock_exp_rec.return_value = expenses
        mock_exp_ana.return_value = expenses
        mock_bud_rec.return_value = budgets
        mock_bud_ana.return_value = budgets
        mock_list_recs.return_value = [
            {"recommendation_id": 1, "title": "Food Budget Nearly Exhausted", "message": "You have consumed 90.0% of your Food budget.", "priority": "high"}
        ]

        dash_res = self.client.get("/api/dashboard?month=2026-12")
        self.assertEqual(dash_res.status_code, 200)
        dash = dash_res.get_json()["data"]
        self.assertEqual(dash["summary"]["total_income"], 150000.0)
        self.assertEqual(dash["summary"]["total_expenses"], 54000.0)
        self.assertEqual(len(dash["charts"]), 6)
        self.assertTrue(dash["ml_summary"]["next_month_prediction"]["has_sufficient_data"])

    @patch("backend.services.analytics_service.budget_model.list_budgets_with_spending", return_value=[])
    @patch("backend.services.analytics_service.income_model.list_income", return_value=[])
    @patch("backend.services.analytics_service.expense_model.list_expenses")
    @patch("backend.services.analytics_service.user_model.get_user_preferences", return_value={"currency_symbol": "₹"})
    def test_analytics_endpoint(self, _mock_p, mock_exp, _mock_inc, _mock_bud):
        mock_exp.return_value = [
            {"expense_id": 1, "description": "Coffee", "amount": Decimal("250.00"), "expense_date": date(2026, 12, 1), "category_name": "Food"},
            {"expense_id": 2, "description": "Laptop bag", "amount": Decimal("2500.00"), "expense_date": date(2026, 12, 5), "category_name": "Shopping"},
        ]
        res = self.client.get("/api/analytics")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertEqual(data["kpis"]["total_expenses"], 2750.0)
        self.assertEqual(data["kpis"]["highest_expense"]["amount"], 2500.0)
        self.assertEqual(data["kpis"]["lowest_expense"]["amount"], 250.0)

    @patch("backend.services.ml_service.income_model.list_income", return_value=[])
    @patch("backend.services.ml_service.expense_model.list_expenses", return_value=[])
    @patch("backend.services.ml_service.ml_model.list_auto_and_corrected_expenses", return_value=[])
    @patch("backend.services.ml_service.user_model.get_user_preferences", return_value={"currency_symbol": "₹"})
    def test_ml_insights_endpoint_returns_three_sections(self, _p, _m, _e, _i):
        res = self.client.get("/api/ml/insights")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["data"]
        self.assertIn("categorization", data)
        self.assertIn("expense_prediction", data)
        self.assertIn("spending_behavior", data)
        self.assertTrue(data["categorization"]["model_ready"])

    def test_strict_exclusion_of_anomaly_detection_across_project(self):
        forbidden = ("isolationforest", "isolation_forest", "anomaly detection", "fraud detection")
        for folder in ("backend", "ml", "frontend", "database"):
            for path in (PROJECT_ROOT / folder).rglob("*"):
                if path.is_file() and path.suffix in {".py", ".html", ".js", ".css", ".sql"}:
                    content = path.read_text(encoding="utf-8", errors="ignore").lower()
                    for term in forbidden:
                        self.assertNotIn(
                            term,
                            content,
                            f"Excluded term '{term}' found in {path}",
                        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
