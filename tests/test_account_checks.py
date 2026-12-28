"""Automatiserade tester för Account Security Auditor (unittest).

Kör från projektmappen med:
    python -m unittest discover -s tests -v

Alla tester använder fast referensdatum (2026-12-28) och är därför oberoende
av dagens datum. Tester som behöver egna JSON-filer använder tempfile.
"""

import json
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

# Med "discover -s tests" är tests/ startmapp, så projektmappen läggs till här.
PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

from account_checks import (  # noqa: E402
    CHECK_ADMIN_MFA,
    CHECK_INACTIVE,
    STATUS_DEVIATION,
    STATUS_NOT_APPLICABLE,
    STATUS_OK,
    STATUS_UNKNOWN,
    check_admin_mfa,
    check_inactive_account,
    run_security_checks,
)
from data_loader import DataLoadError, load_users, validate_account, validate_accounts  # noqa: E402
from report import summarize_results  # noqa: E402

REFERENCE_DATE = date(2026, 12, 28)
USERS_FILE = PROJECT_DIR / "data" / "users.json"


def days_before_reference(days):
    """Returnerar ett datum som ligger `days` dagar före referensdatumet (YYYY-MM-DD)."""
    return (REFERENCE_DATE - timedelta(days=days)).isoformat()


def make_account(**overrides):
    """Skapar ett giltigt testkonto. Fält kan ändras via overrides.

    Ett fält tas bort helt om det anges med värdet MISSING.
    """
    account = {
        "username": "testkonto",
        "role": "user",
        "active": True,
        "mfa_enabled": True,
        "last_login": days_before_reference(1),
    }
    for key, value in overrides.items():
        if value is MISSING:
            account.pop(key, None)
        else:
            account[key] = value
    return account


MISSING = object()


def run_admin_mfa(account):
    """Validerar kontot och kör MFA-kontrollen."""
    return check_admin_mfa(validate_account(account), 0)


def run_inactive(account):
    """Validerar kontot och kör inaktivitetskontrollen med referensdatumet."""
    return check_inactive_account(validate_account(account), 0, REFERENCE_DATE)


class AdminMfaTests(unittest.TestCase):
    def test_1_active_admin_without_mfa_is_deviation(self):
        result = run_admin_mfa(make_account(role="admin", mfa_enabled=False))
        self.assertEqual(result["status"], STATUS_DEVIATION)
        self.assertEqual(result["check"], CHECK_ADMIN_MFA)
        self.assertEqual(result["username"], "testkonto")

    def test_2_active_admin_with_mfa_is_approved(self):
        result = run_admin_mfa(make_account(role="admin", mfa_enabled=True))
        self.assertEqual(result["status"], STATUS_OK)

    def test_6_missing_mfa_field_is_not_assessed_but_inactivity_still_works(self):
        account = make_account(role="admin", mfa_enabled=MISSING)
        self.assertEqual(run_admin_mfa(account)["status"], STATUS_UNKNOWN)
        # Inaktivitetskontrollen behöver inte mfa_enabled och ska fungera som vanligt.
        self.assertEqual(run_inactive(account)["status"], STATUS_OK)
        old_account = make_account(
            role="admin", mfa_enabled=MISSING, last_login=days_before_reference(91)
        )
        self.assertEqual(run_inactive(old_account)["status"], STATUS_DEVIATION)


class InactiveAccountTests(unittest.TestCase):
    def test_3_91_days_since_login_is_deviation(self):
        result = run_inactive(make_account(last_login=days_before_reference(91)))
        self.assertEqual(result["status"], STATUS_DEVIATION)
        self.assertEqual(result["check"], CHECK_INACTIVE)
        self.assertIn("91", result["message"])

    def test_4_exactly_90_days_since_login_is_approved(self):
        result = run_inactive(make_account(last_login=days_before_reference(90)))
        self.assertEqual(result["status"], STATUS_OK)

    def test_5_89_days_since_login_is_approved(self):
        result = run_inactive(make_account(last_login=days_before_reference(89)))
        self.assertEqual(result["status"], STATUS_OK)

    def test_7_invalid_last_login_is_not_assessed(self):
        result = run_inactive(make_account(last_login="2026-13-45"))
        self.assertEqual(result["status"], STATUS_UNKNOWN)

    def test_8_future_last_login_is_not_assessed(self):
        result = run_inactive(make_account(last_login="2026-12-29"))
        self.assertEqual(result["status"], STATUS_UNKNOWN)


class DisabledAccountTests(unittest.TestCase):
    def test_9_disabled_account_is_not_applicable_for_both_checks(self):
        # Gammal inloggning och admin utan MFA: skulle annars vara avvikelse i båda.
        account = make_account(
            role="admin",
            active=False,
            mfa_enabled=False,
            last_login=days_before_reference(200),
        )
        self.assertEqual(run_admin_mfa(account)["status"], STATUS_NOT_APPLICABLE)
        self.assertEqual(run_inactive(account)["status"], STATUS_NOT_APPLICABLE)


class LoadUsersTests(unittest.TestCase):
    def setUp(self):
        # Egen temporär mapp per test; tas bort automatiskt efteråt.
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.temp_path = Path(self.temp_dir.name)

    def test_10_missing_file_raises_data_load_error(self):
        with self.assertRaises(DataLoadError):
            load_users(self.temp_path / "finns_inte.json")

    def test_11_invalid_json_raises_data_load_error(self):
        broken = self.temp_path / "trasig.json"
        broken.write_text('[{"username": "a",', encoding="utf-8")
        with self.assertRaises(DataLoadError):
            load_users(broken)

    def test_valid_temp_file_is_loaded_unchanged(self):
        accounts = [make_account(username="a"), make_account(username="b")]
        path = self.temp_path / "ok.json"
        path.write_text(json.dumps(accounts), encoding="utf-8")
        self.assertEqual(load_users(path), accounts)


class RegressionTests(unittest.TestCase):
    def setUp(self):
        self.users = load_users(USERS_FILE)
        self.validation_results = validate_accounts(self.users)
        self.check_results = run_security_checks(self.validation_results, REFERENCE_DATE)

    def test_12_users_json_gives_expected_summary(self):
        summary = summarize_results(self.validation_results, self.check_results)
        self.assertEqual(summary["accounts"], 10)
        self.assertEqual(summary["check_results"], 20)
        self.assertEqual(summary[STATUS_OK], 8)
        self.assertEqual(summary[STATUS_DEVIATION], 2)
        self.assertEqual(summary[STATUS_UNKNOWN], 2)
        self.assertEqual(summary[STATUS_NOT_APPLICABLE], 8)
        self.assertEqual(summary["validation_problems"], 2)

    def test_12_users_json_deviations_are_bo_admin_and_erik_91dagar(self):
        deviations = {
            (r["username"], r["check"])
            for r in self.check_results
            if r["status"] == STATUS_DEVIATION
        }
        self.assertEqual(
            deviations,
            {("bo_admin", CHECK_ADMIN_MFA), ("erik_91dagar", CHECK_INACTIVE)},
        )


if __name__ == "__main__":
    unittest.main()
