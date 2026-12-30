"""Tester för Account Security Auditor. Kör med:  python -m unittest -v"""

import tempfile
import unittest
from datetime import date
from pathlib import Path

from main import (
    DATA_FILE,
    DEVIATION,
    NOT_APPLICABLE,
    OK,
    UNKNOWN,
    check_admin_mfa,
    check_inactive,
    load_users,
)

TODAY = date(2026, 12, 28)  # Fast datum, så testerna alltid ger samma resultat.


class AdminMfaTests(unittest.TestCase):
    def test_admin_without_mfa(self):
        user = {"role": "admin", "active": True, "mfa_enabled": False}
        self.assertEqual(check_admin_mfa(user), DEVIATION)

    def test_admin_with_mfa(self):
        user = {"role": "admin", "active": True, "mfa_enabled": True}
        self.assertEqual(check_admin_mfa(user), OK)

    def test_missing_or_invalid_information(self):
        self.assertEqual(check_admin_mfa({"role": "admin", "active": True}), UNKNOWN)
        user = {"role": "Admin", "active": True, "mfa_enabled": True}
        self.assertEqual(check_admin_mfa(user), UNKNOWN)
        user = {"role": "admin", "active": "true", "mfa_enabled": True}
        self.assertEqual(check_admin_mfa(user), UNKNOWN)

    def test_normal_user_and_disabled_admin(self):
        self.assertEqual(check_admin_mfa({"role": "user", "active": True}), NOT_APPLICABLE)
        self.assertEqual(check_admin_mfa({"role": "admin", "active": False}), NOT_APPLICABLE)


class InactiveTests(unittest.TestCase):
    def test_90_days_is_ok(self):
        user = {"active": True, "last_login": "2026-09-29"}
        self.assertEqual(check_inactive(user, TODAY), OK)

    def test_91_days_is_deviation(self):
        user = {"active": True, "last_login": "2026-09-28"}
        self.assertEqual(check_inactive(user, TODAY), DEVIATION)

    def test_missing_invalid_or_future_date(self):
        for value in (None, "2026-13-45", "2026-12-29"):
            user = {"active": True, "last_login": value}
            self.assertEqual(check_inactive(user, TODAY), UNKNOWN)

    def test_missing_active_field(self):
        self.assertEqual(check_inactive({"last_login": "2026-12-27"}, TODAY), UNKNOWN)

    def test_disabled_account(self):
        user = {"active": False, "last_login": "2020-01-01"}
        self.assertEqual(check_inactive(user, TODAY), NOT_APPLICABLE)


class LoadUsersTests(unittest.TestCase):
    def test_example_file(self):
        users = load_users(DATA_FILE)
        self.assertEqual(len(users), 10)
        mfa = [u["username"] for u in users if check_admin_mfa(u) == DEVIATION]
        inactive = [u["username"] for u in users if check_inactive(u, TODAY) == DEVIATION]
        self.assertEqual(mfa, ["bo_admin"])
        self.assertEqual(inactive, ["erik_91dagar"])

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            load_users("finns_inte.json")

    def test_invalid_content(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "users.json"
            for content in ("[{", "{}", "[]", "[null]"):
                path.write_text(content, encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_users(path)


if __name__ == "__main__":
    unittest.main()
