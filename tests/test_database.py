"""Phase 2 tests: Validate schema.sql structure, DB config, and optional live MySQL connectivity."""

from pathlib import Path
import re
import sys
import unittest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import Config, get_config
from backend.database.db import check_connection
from backend.database.init_db import split_sql_statements

EXPECTED_TABLES = {
    "users",
    "income",
    "expenses",
    "categories",
    "budgets",
    "predictions",
    "ml_model_metrics",
    "recommendations",
    "user_preferences",
}


class TestDatabasePhase2(unittest.TestCase):
    """Verify MySQL schema design, configuration, and connectivity."""

    def test_schema_file_exists_and_has_all_nine_tables(self):
        schema_file = Config.SCHEMA_PATH
        self.assertTrue(schema_file.exists(), f"Missing schema file at {schema_file}")

        sql_text = schema_file.read_text(encoding="utf-8")
        created_tables = set(
            re.findall(
                r"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+([a-zA-Z_]+)",
                sql_text,
                flags=re.IGNORECASE,
            )
        )
        self.assertEqual(created_tables, EXPECTED_TABLES)

    def test_schema_uses_decimal_for_financial_amounts_and_timestamps(self):
        sql_text = Config.SCHEMA_PATH.read_text(encoding="utf-8")
        self.assertIn("DECIMAL(12, 2)", sql_text)
        self.assertNotIn("FLOAT", sql_text.upper())
        self.assertNotIn("DOUBLE", sql_text.upper())
        self.assertEqual(
            sql_text.count("created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP"),
            9,
        )
        self.assertEqual(
            sql_text.count(
                "updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"
            ),
            9,
        )

    def test_schema_contains_no_anomaly_detection_artifacts(self):
        sql_text = Config.SCHEMA_PATH.read_text(encoding="utf-8").lower()
        for term in ("anomaly", "anomalies", "isolation_forest", "fraud"):
            self.assertNotIn(term, sql_text, f"Forbidden term '{term}' found in schema.sql")

    def test_schema_seeds_all_expense_and_income_categories(self):
        sql_text = Config.SCHEMA_PATH.read_text(encoding="utf-8")
        statements = split_sql_statements(sql_text)
        self.assertGreaterEqual(len(statements), 11)

        expected_expense_cats = [
            "Food", "Transport", "Shopping", "Entertainment", "Bills",
            "Education", "Healthcare", "Rent", "Travel", "Other",
        ]
        expected_income_cats = [
            "Salary", "Freelancing", "Business", "Scholarship", "Investments", "Other",
        ]
        for cat in expected_expense_cats + expected_income_cats:
            self.assertIn(f"'{cat}'", sql_text)

    def test_config_loads_defaults(self):
        cfg = get_config("default")
        self.assertEqual(cfg.DB_PORT, 3306)
        self.assertEqual(cfg.DB_NAME, "personal_finance_ai")
        self.assertEqual(cfg.SCHEMA_PATH.name, "schema.sql")

    def test_live_mysql_connection_when_available(self):
        ok, msg = check_connection()
        if not ok:
            self.skipTest(f"Live MySQL server not yet configured/running: {msg}")
        self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main(verbosity=2)
