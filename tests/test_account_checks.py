"""Automatiserade tester för Account Security Auditor (unittest).

Kör från projektmappen med:
    python -m unittest discover -s tests -v

Alla tester använder fast referensdatum (2026-12-28) och är därför oberoende
av dagens datum. Tester som behöver egna JSON-filer använder tempfile.
data/users.json läses bara av regressionstesterna och ändras aldrig.

Numreringen test_1 ... test_12 hör till uppgift 7, test_13 ... test_24 till uppgift 9.
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from collections import Counter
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
from main import EXIT_ERROR, EXIT_OK, main  # noqa: E402
from report import build_security_report, summarize_results  # noqa: E402

REFERENCE_DATE = date(2026, 12, 28)
USERS_FILE = PROJECT_DIR / "data" / "users.json"

# Markerar att ett fält ska tas bort helt från ett testkonto.
MISSING = object()


def days_before_reference(days):
    """Returnerar ett datum som ligger `days` dagar före referensdatumet (YYYY-MM-DD)."""
    return (REFERENCE_DATE - timedelta(days=days)).isoformat()


def make_account(**overrides):
    """Skapar ett giltigt testkonto. Fält ändras via overrides; MISSING tar bort fältet."""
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


def run_admin_mfa(account):
    """Validerar kontot och kör MFA-kontrollen."""
    return check_admin_mfa(validate_account(account), 0)


def run_inactive(account):
    """Validerar kontot och kör inaktivitetskontrollen med referensdatumet."""
    return check_inactive_account(validate_account(account), 0, REFERENCE_DATE)


def run_main(data_file):
    """Kör main() och returnerar (exitkod, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        exit_code = main(data_file, REFERENCE_DATE)
    return exit_code, out.getvalue(), err.getvalue()


def report_section(report, title, next_title):
    """Returnerar den del av rapporten som ligger mellan två rubriker."""
    start = report.index(title)
    end = report.index(next_title, start)
    return report[start:end]


class TempDirTestCase(unittest.TestCase):
    """Basklass: ger varje test en egen temporär mapp som städas bort efteråt."""

    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.temp_path = Path(temp_dir.name)

    def write_json(self, name, data):
        path = self.temp_path / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path


class AdminMfaTests(unittest.TestCase):
    def test_1_active_admin_without_mfa_is_deviation(self):
        result = run_admin_mfa(make_account(role="admin", mfa_enabled=False))
        self.assertEqual(result["status"], STATUS_DEVIATION)
        self.assertEqual(result["check"], CHECK_ADMIN_MFA)
        self.assertEqual(result["username"], "testkonto")

    def test_2_active_admin_with_mfa_is_approved(self):
        result = run_admin_mfa(make_account(role="admin", mfa_enabled=True))
        self.assertEqual(result["status"], STATUS_OK)

    def test_6a_missing_mfa_field_gives_not_assessed_for_mfa_check(self):
        result = run_admin_mfa(make_account(role="admin", mfa_enabled=MISSING))
        self.assertEqual(result["status"], STATUS_UNKNOWN)

    def test_6b_missing_mfa_field_does_not_break_inactivity_check_when_recent(self):
        result = run_inactive(make_account(role="admin", mfa_enabled=MISSING))
        self.assertEqual(result["status"], STATUS_OK)

    def test_6c_missing_mfa_field_does_not_break_inactivity_check_when_old(self):
        account = make_account(
            role="admin", mfa_enabled=MISSING, last_login=days_before_reference(91)
        )
        self.assertEqual(run_inactive(account)["status"], STATUS_DEVIATION)

    def test_16_invalid_mfa_type_for_active_admin_is_not_assessed(self):
        for bad_value in ("true", "false", None, 1, 0):
            with self.subTest(mfa_enabled=bad_value):
                result = run_admin_mfa(make_account(role="admin", mfa_enabled=bad_value))
                self.assertEqual(result["status"], STATUS_UNKNOWN)

    def test_16b_invalid_mfa_type_is_not_applicable_for_non_admin(self):
        # mfa_enabled behövs bara för administratörer, så kontrollen gäller inte här.
        result = run_admin_mfa(make_account(role="user", mfa_enabled="true"))
        self.assertEqual(result["status"], STATUS_NOT_APPLICABLE)

    def test_15_invalid_role_value_is_not_assessed_for_active_account(self):
        for bad_role in ("Admin", "administrator", "", None):
            with self.subTest(role=bad_role):
                # mfa_enabled=False: ska inte kunna bli "godkand" bara för att role är fel.
                result = run_admin_mfa(make_account(role=bad_role, mfa_enabled=False))
                self.assertEqual(result["status"], STATUS_UNKNOWN)

    def test_14_invalid_active_type_is_not_assessed_for_admin_mfa_check(self):
        for bad_value in ("false", "true", 0, 1, None):
            with self.subTest(active=bad_value):
                result = run_admin_mfa(make_account(role="admin", active=bad_value))
                self.assertEqual(result["status"], STATUS_UNKNOWN)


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

    def test_17_login_on_reference_date_is_approved(self):
        result = run_inactive(make_account(last_login=REFERENCE_DATE.isoformat()))
        self.assertEqual(result["status"], STATUS_OK)
        self.assertIn("0 dagar", result["message"])

    def test_7_invalid_last_login_is_not_assessed(self):
        for bad_value in ("2026-13-45", "inte-ett-datum", "2026-12-01T10:00:00", 20261201, None):
            with self.subTest(last_login=bad_value):
                result = run_inactive(make_account(last_login=bad_value))
                self.assertEqual(result["status"], STATUS_UNKNOWN)

    def test_8_future_last_login_is_not_assessed(self):
        result = run_inactive(make_account(last_login="2026-12-29"))
        self.assertEqual(result["status"], STATUS_UNKNOWN)

    def test_7b_invalid_or_future_last_login_does_not_affect_mfa_check(self):
        for bad_login in ("2026-13-45", "2026-12-29"):
            with self.subTest(last_login=bad_login):
                account = make_account(role="admin", mfa_enabled=False, last_login=bad_login)
                self.assertEqual(run_admin_mfa(account)["status"], STATUS_DEVIATION)

    def test_14b_invalid_active_type_is_not_assessed_for_inactivity_check(self):
        for bad_value in ("false", 0, None):
            with self.subTest(active=bad_value):
                # Gammal inloggning: ska inte bli "godkand" eller "avvikelse" när active är ogiltigt.
                account = make_account(active=bad_value, last_login=days_before_reference(200))
                self.assertEqual(run_inactive(account)["status"], STATUS_UNKNOWN)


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

    def test_18_disabled_account_with_invalid_role_is_not_applicable_for_both_checks(self):
        account = make_account(
            role="Admin", active=False, mfa_enabled=False, last_login=days_before_reference(200)
        )
        self.assertEqual(run_admin_mfa(account)["status"], STATUS_NOT_APPLICABLE)
        self.assertEqual(run_inactive(account)["status"], STATUS_NOT_APPLICABLE)


class NonDictionaryAccountTests(unittest.TestCase):
    def test_13_non_dictionary_account_is_not_assessed_by_both_checks(self):
        for bad_account in (None, "text", 42, ["lista"], True):
            with self.subTest(account=bad_account):
                validation = validate_account(bad_account)
                self.assertEqual([p["field"] for p in validation["problems"]], ["account"])
                mfa = check_admin_mfa(validation, 0)
                inactive = check_inactive_account(validation, 0, REFERENCE_DATE)
                self.assertEqual(mfa["status"], STATUS_UNKNOWN)
                self.assertEqual(inactive["status"], STATUS_UNKNOWN)
                self.assertIsNone(mfa["username"])
                self.assertIsNone(inactive["username"])


class LoadUsersTests(TempDirTestCase):
    def test_10_missing_file_raises_data_load_error(self):
        with self.assertRaises(DataLoadError):
            load_users(self.temp_path / "finns_inte.json")

    def test_11_invalid_json_raises_data_load_error(self):
        broken = self.temp_path / "trasig.json"
        broken.write_text('[{"username": "a",', encoding="utf-8")
        with self.assertRaises(DataLoadError):
            load_users(broken)

    def test_19_json_with_wrong_top_level_type_raises_data_load_error(self):
        for name, content in (
            ("objekt", {"username": "a"}),
            ("text", "bara text"),
            ("null", None),
            ("tal", 42),
        ):
            with self.subTest(top_level=name):
                path = self.write_json(f"{name}.json", content)
                with self.assertRaises(DataLoadError):
                    load_users(path)

    def test_20_invalid_utf8_raises_data_load_error(self):
        path = self.temp_path / "latin1.json"
        path.write_bytes(b'[{"username": "\xff\xfe"}]')
        with self.assertRaises(DataLoadError):
            load_users(path)

    def test_25_utf8_file_with_bom_is_loaded_with_unchanged_content(self):
        accounts = [
            make_account(username="åsa_admin", role="admin", mfa_enabled=False),
            make_account(username="björn_användare", last_login="2026-12-01"),
        ]
        path = self.temp_path / "med_bom.json"
        # utf-8-sig skriver BOM (EF BB BF) först i filen.
        path.write_text(json.dumps(accounts, ensure_ascii=False), encoding="utf-8-sig")
        self.assertTrue(path.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertEqual(load_users(path), accounts)

    def test_25b_utf8_file_without_bom_is_still_loaded_with_unchanged_content(self):
        accounts = [make_account(username="åsa_admin"), make_account(username="björn")]
        path = self.temp_path / "utan_bom.json"
        path.write_text(json.dumps(accounts, ensure_ascii=False), encoding="utf-8")
        self.assertFalse(path.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertEqual(load_users(path), accounts)

    def test_valid_temp_file_is_loaded_unchanged(self):
        accounts = [make_account(username="a"), make_account(username="b")]
        path = self.write_json("ok.json", accounts)
        self.assertEqual(load_users(path), accounts)


class EmptyUserListTests(TempDirTestCase):
    def test_21_empty_user_list_gives_zero_accounts_and_no_false_all_clear(self):
        users = load_users(self.write_json("tom.json", []))
        validation_results = validate_accounts(users)
        check_results = run_security_checks(validation_results, REFERENCE_DATE)
        summary = summarize_results(validation_results, check_results)
        self.assertEqual(summary["accounts"], 0)
        self.assertEqual(summary["check_results"], 0)

        report = build_security_report("tom.json", REFERENCE_DATE, validation_results, check_results)
        self.assertIn("Ingen bedömning kan göras", report)
        self.assertNotIn("Inga avvikelser hittades och alla tillämpliga kontroller", report)


class MainTests(TempDirTestCase):
    def test_22_main_with_missing_file_returns_error_and_no_report(self):
        exit_code, out, err = run_main(self.temp_path / "finns_inte.json")
        self.assertEqual(exit_code, EXIT_ERROR)
        self.assertEqual(out, "")
        self.assertIn("FEL", err)
        self.assertIn("finns_inte.json", err)

    def test_23_main_with_valid_file_returns_ok_and_correct_report(self):
        accounts = [
            make_account(username="admin_utan_mfa", role="admin", mfa_enabled=False),
            make_account(username="vanlig_anvandare"),
        ]
        exit_code, out, err = run_main(self.write_json("konton.json", accounts))
        self.assertEqual(exit_code, EXIT_OK)
        self.assertEqual(err, "")
        self.assertIn("2026-12-28", out)
        self.assertRegex(out, r"Analyserade användarkonton:\s+2\b")
        self.assertRegex(out, r"Genomförda kontrollförsök:\s+4\b")
        self.assertRegex(out, r"Säkerhetsavvikelser \(avvikelse\):\s+1\b")
        # Avvikelsen ska stå under rubriken för säkerhetsavvikelser.
        deviations = report_section(out, "SÄKERHETSAVVIKELSER", "EJ BEDÖMBARA KONTROLLER")
        self.assertIn("admin_utan_mfa", deviations)
        self.assertNotIn("vanlig_anvandare", deviations)


class ReportTests(unittest.TestCase):
    def test_24_not_assessed_checks_are_shown_separately_and_not_counted_as_approved(self):
        accounts = [
            make_account(username="ok_konto"),
            make_account(username="ovisst_konto", last_login="2026-13-45"),
        ]
        validation_results = validate_accounts(accounts)
        check_results = run_security_checks(validation_results, REFERENCE_DATE)
        report = build_security_report("x.json", REFERENCE_DATE, validation_results, check_results)

        unknown = report_section(report, "EJ BEDÖMBARA KONTROLLER", "VALIDERINGSPROBLEM")
        approved = report_section(report, "GODKÄNDA KONTROLLER", "EJ TILLÄMPLIGA KONTROLLER")
        self.assertIn("ovisst_konto", unknown)
        self.assertNotIn("ovisst_konto", approved)
        self.assertIn("ok_konto", approved)

        summary = summarize_results(validation_results, check_results)
        self.assertEqual(summary[STATUS_UNKNOWN], 1)
        self.assertEqual(summary[STATUS_OK], 1)  # bara ok_kontos inaktivitetskontroll
        self.assertIn("INTE godkända", report)


class RegressionTests(unittest.TestCase):
    """Regressionstest mot data/users.json (läses bara, ändras aldrig)."""

    def setUp(self):
        self.users = load_users(USERS_FILE)
        self.validation_results = validate_accounts(self.users)
        self.check_results = run_security_checks(self.validation_results, REFERENCE_DATE)
        self.status_by_key = {
            (r["username"], r["check"]): r["status"] for r in self.check_results
        }

    def test_12a_users_json_has_expected_status_counts(self):
        # Räknas direkt från resultaten, oberoende av summarize_results().
        counts = Counter(r["status"] for r in self.check_results)
        self.assertEqual(len(self.users), 10)
        self.assertEqual(len(self.validation_results), 10)
        self.assertEqual(len(self.check_results), 20)
        self.assertEqual(counts[STATUS_OK], 8)
        self.assertEqual(counts[STATUS_DEVIATION], 2)
        self.assertEqual(counts[STATUS_UNKNOWN], 2)
        self.assertEqual(counts[STATUS_NOT_APPLICABLE], 8)
        self.assertEqual(sum(counts.values()), 20)

    def test_12b_users_json_has_exactly_two_validation_problems_on_expected_fields(self):
        problems = {
            (vr["account"]["username"], problem["field"])
            for vr in self.validation_results
            for problem in vr["problems"]
        }
        total_problems = sum(len(vr["problems"]) for vr in self.validation_results)
        self.assertEqual(total_problems, 2)
        self.assertEqual(
            problems,
            {("ivar_admin_utan_mfa_falt", "mfa_enabled"), ("jonna_ogiltigt_datum", "last_login")},
        )

    def test_12c_users_json_deviations_are_exactly_bo_admin_and_erik_91dagar(self):
        deviations = {key for key, status in self.status_by_key.items() if status == STATUS_DEVIATION}
        self.assertEqual(
            deviations,
            {("bo_admin", CHECK_ADMIN_MFA), ("erik_91dagar", CHECK_INACTIVE)},
        )

    def test_12d_users_json_not_assessed_are_exactly_ivar_mfa_and_jonna_inactivity(self):
        unknown = {key for key, status in self.status_by_key.items() if status == STATUS_UNKNOWN}
        self.assertEqual(
            unknown,
            {("ivar_admin_utan_mfa_falt", CHECK_ADMIN_MFA), ("jonna_ogiltigt_datum", CHECK_INACTIVE)},
        )

    def test_12e_users_json_individual_accounts_have_expected_results(self):
        expected = {
            ("bo_admin", CHECK_ADMIN_MFA): STATUS_DEVIATION,
            ("erik_91dagar", CHECK_INACTIVE): STATUS_DEVIATION,
            ("ivar_admin_utan_mfa_falt", CHECK_ADMIN_MFA): STATUS_UNKNOWN,
            ("ivar_admin_utan_mfa_falt", CHECK_INACTIVE): STATUS_OK,
            ("jonna_ogiltigt_datum", CHECK_INACTIVE): STATUS_UNKNOWN,
            ("jonna_ogiltigt_datum", CHECK_ADMIN_MFA): STATUS_NOT_APPLICABLE,
            ("frida_90dagar", CHECK_INACTIVE): STATUS_OK,
            ("gustav_89dagar", CHECK_INACTIVE): STATUS_OK,
            ("anna_admin", CHECK_ADMIN_MFA): STATUS_OK,
            ("hanna_inaktiv_admin", CHECK_ADMIN_MFA): STATUS_NOT_APPLICABLE,
            ("hanna_inaktiv_admin", CHECK_INACTIVE): STATUS_NOT_APPLICABLE,
        }
        for key, status in expected.items():
            with self.subTest(account=key[0], check=key[1]):
                self.assertEqual(self.status_by_key[key], status)

    def test_12f_summarize_results_agrees_with_directly_counted_results(self):
        summary = summarize_results(self.validation_results, self.check_results)
        counts = Counter(r["status"] for r in self.check_results)
        for status in (STATUS_OK, STATUS_DEVIATION, STATUS_UNKNOWN, STATUS_NOT_APPLICABLE):
            self.assertEqual(summary[status], counts[status])
        self.assertEqual(summary["validation_problems"], 2)


if __name__ == "__main__":
    unittest.main()
