"""Phase 3 tests: Flask REST API setup, JSON serialization, error handling, and validators."""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app import create_app
from backend.utils.auth_middleware import login_required
from backend.utils.responses import ValidationError, success_response
from backend.utils.validators import (
    validate_choice,
    validate_email,
    validate_iso_date,
    validate_month_string,
    validate_positive_decimal,
)


class TestFlaskAppPhase3(unittest.TestCase):
    """Verify Flask app factory, REST endpoints, middleware, and validators."""

    def setUp(self):
        self.app = create_app("testing")

        @self.app.route("/api/_test/decimal")
        def _test_decimal_route():
            return success_response(
                data={
                    "amount": Decimal("450.75"),
                    "date": date(2026, 12, 17),
                    "timestamp": datetime(2026, 12, 17, 18, 30, 0),
                }
            )

        @self.app.route("/api/_test/protected")
        @login_required
        def _test_protected_route():
            return success_response(data={"ok": True})

        self.client = self.app.test_client()

    def test_root_endpoint_returns_json_status(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["health_endpoint"], "/api/health")

    def test_decimal_and_date_json_serialization(self):
        res = self.client.get("/api/_test/decimal")
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertEqual(body["data"]["amount"], 450.75)
        self.assertEqual(body["data"]["date"], "2026-12-17")
        self.assertEqual(body["data"]["timestamp"], "2026-12-17T18:30:00")

    @patch("backend.services.health_service.check_connection", return_value=(True, "Connected OK"))
    def test_health_endpoint_when_db_connected(self, _mock_check):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["status"], "healthy")
        self.assertIn("random_forest", body["data"]["ml_models_ready"])
        self.assertIn("linear_regression", body["data"]["ml_models_ready"])
        self.assertIn("kmeans", body["data"]["ml_models_ready"])

    @patch("backend.services.health_service.check_connection", return_value=(False, "DB down"))
    def test_health_endpoint_when_db_unavailable(self, _mock_check):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 503)
        body = res.get_json()
        self.assertEqual(body["data"]["status"], "degraded")
        self.assertFalse(body["data"]["database"]["connected"])

    @patch("backend.services.health_service.fetch_all")
    def test_categories_endpoint_and_query_validation(self, mock_fetch_all):
        mock_fetch_all.return_value = [
            {"category_id": 1, "name": "Food", "category_type": "expense"}
        ]
        res = self.client.get("/api/categories?type=expense")
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["count"], 1)

        bad_res = self.client.get("/api/categories?type=invalid")
        self.assertEqual(bad_res.status_code, 400)
        bad_body = bad_res.get_json()
        self.assertFalse(bad_body["success"])
        self.assertEqual(bad_body["error_code"], "VALIDATION_ERROR")

    def test_404_and_405_return_json(self):
        res_404 = self.client.get("/api/does-not-exist")
        self.assertEqual(res_404.status_code, 404)
        self.assertFalse(res_404.get_json()["success"])

        res_405 = self.client.post("/api/health")
        self.assertEqual(res_405.status_code, 405)
        self.assertFalse(res_405.get_json()["success"])

    def test_login_required_middleware_blocks_unauthenticated_requests(self):
        res = self.client.get("/api/_test/protected")
        self.assertEqual(res.status_code, 401)
        body = res.get_json()
        self.assertFalse(body["success"])
        self.assertEqual(body["error_code"], "UNAUTHORIZED")

        with self.client.session_transaction() as sess:
            sess["user_id"] = 42
        ok_res = self.client.get("/api/_test/protected")
        self.assertEqual(ok_res.status_code, 200)
        self.assertTrue(ok_res.get_json()["data"]["ok"])

    def test_validators(self):
        self.assertEqual(validate_email("  User@Example.COM "), "user@example.com")
        self.assertEqual(validate_positive_decimal("450.5"), Decimal("450.50"))
        self.assertEqual(validate_iso_date("2026-12-17"), date(2026, 12, 17))
        self.assertEqual(validate_month_string("2026-12"), "2026-12")
        self.assertEqual(validate_choice("UPI", ["Cash", "UPI"], "Payment Method"), "UPI")

        with self.assertRaises(ValidationError):
            validate_positive_decimal("-10")
        with self.assertRaises(ValidationError):
            validate_email("not-an-email")
        with self.assertRaises(ValidationError):
            validate_month_string("2026-13")


if __name__ == "__main__":
    unittest.main(verbosity=2)
