"""Account Security Auditor: hittar enkla säkerhetsbrister bland användarkonton.

Kör programmet med:  python main.py
"""

import json
import sys
from datetime import date
from pathlib import Path

DATA_FILE = Path(__file__).parent / "data" / "users.json"
MAX_DAYS = 90

OK = "godkänd"
DEVIATION = "AVVIKELSE"
UNKNOWN = "ej bedömd"
NOT_APPLICABLE = "gäller ej"


def load_users(path):
    """Läser JSON-filen och returnerar en lista med konton."""
    with open(path, encoding="utf-8-sig") as file:
        users = json.load(file)

    if not isinstance(users, list) or len(users) == 0:
        raise ValueError("Filen måste innehålla en lista med minst ett konto.")
    for user in users:
        if not isinstance(user, dict):
            raise ValueError("Varje konto i listan måste vara ett objekt.")
    return users


def check_admin_mfa(user):
    """Kontroll 1: aktiva administratörer måste ha MFA."""
    active = user.get("active")
    role = user.get("role")
    mfa = user.get("mfa_enabled")

    if active is False or role == "user":
        return NOT_APPLICABLE
    if active is not True or role != "admin":
        return UNKNOWN
    if mfa is True:
        return OK
    if mfa is False:
        return DEVIATION
    return UNKNOWN


def check_inactive(user, today):
    """Kontroll 2: aktiva konton ska ha loggat in de senaste 90 dagarna."""
    active = user.get("active")

    if active is False:
        return NOT_APPLICABLE
    if active is not True:
        return UNKNOWN

    try:
        last_login = date.fromisoformat(user.get("last_login"))
    except (TypeError, ValueError):
        return UNKNOWN  # Datumet saknas eller är ogiltigt.

    days = (today - last_login).days
    if days < 0:
        return UNKNOWN  # Datumet ligger i framtiden.
    if days > MAX_DAYS:
        return DEVIATION
    return OK


def print_report(users, today):
    """Kör kontrollerna och skriver ut en tabell och en sammanfattning."""
    results = []
    print(f"ACCOUNT SECURITY AUDITOR ({today})\n")
    print(f"{'Konto':<28}{'Admin-MFA':<14}Inloggning")
    print("-" * 52)

    for user in users:
        name = str(user.get("username", "(namn saknas)"))
        mfa = check_admin_mfa(user)
        inactive = check_inactive(user, today)
        results += [mfa, inactive]
        print(f"{name:<28}{mfa:<14}{inactive}")

    print(f"\nKonton:           {len(users)}")
    print(f"Avvikelser:       {results.count(DEVIATION)}")
    print(f"Ej bedömda:       {results.count(UNKNOWN)} (räknas inte som godkända)")


def main():
    try:
        users = load_users(DATA_FILE)
    except (OSError, ValueError) as error:  # Ogiltig JSON är också ett ValueError.
        sys.exit(f"FEL: Kunde inte läsa {DATA_FILE}: {error}")
    print_report(users, date.today())


if __name__ == "__main__":
    main()
