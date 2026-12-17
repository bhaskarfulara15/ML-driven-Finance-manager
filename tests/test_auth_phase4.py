"""Phase 4 tests: User registration, login, logout, session security, profile, password, and preferences."""

from decimal import Decimal
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from werkzeug.security import check_password_hash, generate_password_hash

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app import create_app


class TestAuthPhase4(unittest.TestCase):
    """Verify authentication, password hashing, authorization, and profile/preferences APIs."""

    def setUp(self):
        self.app = create_app("testing")
        self.client = self.app.test_client()

    @patch("backend.services.auth_service.user_model.find_user_by_id")
    @patch("backend.services.auth_service.user_model.create_user_with_preferences")
    @patch("backend.services.auth_service.user_model.find_user_by_email")
    def test_register_hashes_password_and_sets_session(
        self, mock_find_email, mock_create_user, mock_find_id
    ):
        mock_find_email.return_value = None
        mock_create_user.return_value = 7
        mock_find_id.return_value = {
            "user_id": 7,
            "full_name": "Aarav Sharma",
            "email": "aarav@example.com",
            "phone": "9876543210",
            "occupation": "Student",
            "monthly_income_target": Decimal("25000.00"),
            "is_active": True,
        }

        res = self.client.post(
            "/api/auth/register",
            json={
                "full_name": "Aarav Sharma",
                "email": "Aarav@Example.com",
                "password": "Password123",
                "phone": "9876543210",
                "occupation": "Student",
                "monthly_income_target": 25000,
            },
        )
        self.assertEqual(res.status_code, 201)
        body = res.get_json()
        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["user"]["user_id"], 7)
        self.assertNotIn("password_hash", body["data"]["user"])

        # Verify stored password hash is hashed (not plain text)
        create_kwargs = mock_create_user.call_args.kwargs
        self.assertNotEqual(create_kwargs["password_hash"], "Password123")
        self.assertTrue(check_password_hash(create_kwargs["password_hash"], "Password123"))

        with self.client.session_transaction() as sess:
            self.assertEqual(sess["user_id"], 7)

    @patch("backend.services.auth_service.user_model.find_user_by_email")
    def test_register_duplicate_email_returns_409(self, mock_find_email):
        mock_find_email.return_value = {"user_id": 1, "email": "dup@example.com"}

        res = self.client.post(
            "/api/auth/register",
            json={
                "full_name": "Test User",
                "email": "dup@example.com",
                "password": "Password123",
            },
        )
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.get_json()["error_code"], "CONFLICT")

    def test_register_weak_password_returns_400(self):
        res = self.client.post(
            "/api/auth/register",
            json={
                "full_name": "Test User",
                "email": "weak@example.com",
                "password": "short",
            },
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()["error_code"], "VALIDATION_ERROR")

    @patch("backend.services.auth_service.user_model.find_user_by_id")
    @patch("backend.services.auth_service.user_model.update_last_login")
    @patch("backend.services.auth_service.user_model.find_user_by_email")
    def test_login_and_logout_flow(self, mock_find_email, mock_update_login, mock_find_id):
        pw_hash = generate_password_hash("SecretPass1")
        mock_find_email.return_value = {
            "user_id": 12,
            "full_name": "Priya Verma",
            "email": "priya@example.com",
            "password_hash": pw_hash,
            "is_active": True,
        }
        mock_find_id.return_value = {
            "user_id": 12,
            "full_name": "Priya Verma",
            "email": "priya@example.com",
            "is_active": True,
        }

        login_res = self.client.post(
            "/api/auth/login",
            json={"email": "priya@example.com", "password": "SecretPass1"},
        )
        self.assertEqual(login_res.status_code, 200)
        self.assertNotIn("password_hash", login_res.get_json()["data"]["user"])
        mock_update_login.assert_called_once_with(12)

        with self.client.session_transaction() as sess:
            self.assertEqual(sess["user_id"], 12)

        logout_res = self.client.post("/api/auth/logout")
        self.assertEqual(logout_res.status_code, 200)
        with self.client.session_transaction() as sess:
            self.assertNotIn("user_id", sess)

    @patch("backend.services.auth_service.user_model.find_user_by_email")
    def test_login_wrong_password_returns_401(self, mock_find_email):
        mock_find_email.return_value = {
            "user_id": 12,
            "email": "priya@example.com",
            "password_hash": generate_password_hash("CorrectPass1"),
            "is_active": True,
        }
        res = self.client.post(
            "/api/auth/login",
            json={"email": "priya@example.com", "password": "WrongPassword1"},
        )
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.get_json()["error_code"], "UNAUTHORIZED")

    def test_protected_auth_routes_require_login(self):
        for method, path in [
            ("GET", "/api/auth/me"),
            ("GET", "/api/auth/profile"),
            ("PUT", "/api/auth/profile"),
            ("PUT", "/api/auth/change-password"),
            ("GET", "/api/auth/preferences"),
            ("PUT", "/api/auth/preferences"),
        ]:
            res = self.client.open(path, method=method, json={})
            self.assertEqual(res.status_code, 401, f"{method} {path} should require login")

    @patch("backend.services.auth_service.user_model.update_user_profile")
    @patch("backend.services.auth_service.user_model.find_user_by_id")
    def test_profile_update_uses_session_user_id(self, mock_find_id, mock_update_profile):
        mock_find_id.side_effect = [
            {
                "user_id": 5,
                "full_name": "Old Name",
                "email": "user5@example.com",
                "phone": None,
                "occupation": None,
                "monthly_income_target": Decimal("10000.00"),
                "is_active": True,
            },
            {
                "user_id": 5,
                "full_name": "New Name",
                "email": "user5@example.com",
                "phone": "9999988888",
                "occupation": "Developer",
                "monthly_income_target": Decimal("40000.00"),
                "is_active": True,
            },
        ]

        with self.client.session_transaction() as sess:
            sess["user_id"] = 5

        res = self.client.put(
            "/api/auth/profile",
            json={
                "user_id": 999,  # Should be ignored in favor of session user_id=5
                "full_name": "New Name",
                "phone": "9999988888",
                "occupation": "Developer",
                "monthly_income_target": 40000,
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["data"]["user"]["user_id"], 5)
        mock_update_profile.assert_called_once()
        self.assertEqual(mock_update_profile.call_args.kwargs["user_id"], 5)

    @patch("backend.services.auth_service.user_model.update_password_hash")
    @patch("backend.services.auth_service.user_model.find_user_by_id")
    def test_change_password_verifies_current_and_updates_hash(
        self, mock_find_id, mock_update_hash
    ):
        mock_find_id.return_value = {
            "user_id": 5,
            "password_hash": generate_password_hash("OldPass123"),
        }

        with self.client.session_transaction() as sess:
            sess["user_id"] = 5

        bad_res = self.client.put(
            "/api/auth/change-password",
            json={
                "current_password": "WrongOld123",
                "new_password": "NewPass123",
                "confirm_password": "NewPass123",
            },
        )
        self.assertEqual(bad_res.status_code, 401)

        ok_res = self.client.put(
            "/api/auth/change-password",
            json={
                "current_password": "OldPass123",
                "new_password": "NewPass123",
                "confirm_password": "NewPass123",
            },
        )
        self.assertEqual(ok_res.status_code, 200)
        mock_update_hash.assert_called_once()
        updated_hash = mock_update_hash.call_args.args[1]
        self.assertTrue(check_password_hash(updated_hash, "NewPass123"))

    @patch("backend.services.auth_service.user_model.upsert_user_preferences")
    @patch("backend.services.auth_service.user_model.get_user_preferences")
    def test_preferences_update(self, mock_get_prefs, mock_upsert_prefs):
        mock_get_prefs.side_effect = [
            {
                "preference_id": 1,
                "user_id": 5,
                "currency_symbol": "₹",
                "currency_code": "INR",
                "monthly_savings_goal": Decimal("5000.00"),
                "budget_alert_75": True,
                "budget_alert_90": True,
                "budget_alert_100": True,
                "auto_categorize_enabled": True,
                "theme": "light",
            },
            {
                "preference_id": 1,
                "user_id": 5,
                "currency_symbol": "₹",
                "currency_code": "INR",
                "monthly_savings_goal": Decimal("12000.00"),
                "budget_alert_75": True,
                "budget_alert_90": True,
                "budget_alert_100": False,
                "auto_categorize_enabled": True,
                "theme": "dark",
            },
        ]

        with self.client.session_transaction() as sess:
            sess["user_id"] = 5

        res = self.client.put(
            "/api/auth/preferences",
            json={
                "currency_code": "INR",
                "monthly_savings_goal": 12000,
                "budget_alert_100": False,
                "theme": "dark",
            },
        )
        self.assertEqual(res.status_code, 200)
        mock_upsert_prefs.assert_called_once()
        self.assertEqual(res.get_json()["data"]["preferences"]["theme"], "dark")


if __name__ == "__main__":
    unittest.main(verbosity=2)
