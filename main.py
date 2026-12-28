"""Startpunkt för Account Security Auditor.

Kör programmet med:  python main.py

Exitkoder:
    0 = Analysen genomfördes (kan ändå innehålla säkerhetsavvikelser).
    1 = Programmet kunde inte genomföra analysen.
"""

import sys
from datetime import date
from pathlib import Path

from account_checks import run_security_checks
from data_loader import DataLoadError, load_users, validate_accounts
from report import print_security_report

EXIT_OK = 0
EXIT_ERROR = 1

# Sökvägen utgår från den här filens mapp, inte från terminalens arbetskatalog.
PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_FILE = PROJECT_DIR / "data" / "users.json"


def main(data_file=None, reference_date=None):
    """Samordnar programmet och returnerar en exitkod.

    data_file:      sökväg till JSON-filen (standard: data/users.json).
    reference_date: ett datetime.date (standard: dagens datum).
    """
    if data_file is None:
        data_file = DEFAULT_DATA_FILE
    if reference_date is None:
        reference_date = date.today()

    try:
        users = load_users(data_file)
    except DataLoadError as error:
        print(f"FEL: Analysen kunde inte genomföras. {error}", file=sys.stderr)
        return EXIT_ERROR

    validation_results = validate_accounts(users)
    check_results = run_security_checks(validation_results, reference_date)
    print_security_report(data_file, reference_date, validation_results, check_results)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
