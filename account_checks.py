"""Säkerhetskontroller för användarkonton.

Kontrollerna tar emot resultat från data_loader.validate_accounts():
    {"account": <kontot>, "problems": [{"field": ..., "message": ...}, ...]}

Varje kontroll returnerar en dictionary med:
    username  - kontots användarnamn, eller None om det saknas/är ogiltigt
    position  - kontots plats i datalistan (börjar på 0), så resultatet alltid kan kopplas till kontot
    check     - kontrollens namn
    status    - "godkand", "avvikelse", "ej_bedomt" eller "ej_tillamplig"
    message   - förklaring på klartext
"""

from datetime import datetime

STATUS_OK = "godkand"
STATUS_DEVIATION = "avvikelse"
STATUS_UNKNOWN = "ej_bedomt"
STATUS_NOT_APPLICABLE = "ej_tillamplig"

CHECK_ADMIN_MFA = "admin_mfa"
CHECK_INACTIVE = "inaktivt_konto"

MAX_DAYS_SINCE_LOGIN = 90


def get_problem_fields(validation_result):
    """Returnerar en lista med namnen på de fält som har valideringsproblem."""
    fields = []
    for problem in validation_result["problems"]:
        fields.append(problem["field"])
    return fields


def make_result(validation_result, position, check, status, message):
    """Skapar en resultat-dictionary med samma struktur för alla kontroller."""
    account = validation_result["account"]
    username = None
    if isinstance(account, dict) and "username" not in get_problem_fields(validation_result):
        username = account.get("username")
    return {
        "username": username,
        "position": position,
        "check": check,
        "status": status,
        "message": message,
    }


def check_admin_mfa(validation_result, position):
    """Kontroll 1: Aktiva administratörer måste ha MFA aktiverat.

    Behöver endast fälten active, role och mfa_enabled.
    """
    problem_fields = get_problem_fields(validation_result)

    def result(status, message):
        return make_result(validation_result, position, CHECK_ADMIN_MFA, status, message)

    if "account" in problem_fields:
        return result(STATUS_UNKNOWN, "Kontot har ogiltigt format och kan inte bedömas.")

    account = validation_result["account"]
    active_ok = "active" not in problem_fields
    role_ok = "role" not in problem_fields

    # Först: kan vi säkert säga att kontrollen inte gäller?
    if active_ok and account["active"] is False:
        return result(STATUS_NOT_APPLICABLE, "Kontot är inaktiverat.")
    if role_ok and account["role"] != "admin":
        return result(STATUS_NOT_APPLICABLE, "Kontot är inte en administratör.")

    # Annars måste både active och role vara giltiga för att vi ska kunna avgöra något.
    if not active_ok or not role_ok:
        return result(
            STATUS_UNKNOWN,
            "Fältet active eller role saknas/är ogiltigt, så det går inte att avgöra om kontrollen gäller.",
        )

    # Kontot är en aktiv administratör: nu behövs mfa_enabled.
    if "mfa_enabled" in problem_fields:
        return result(STATUS_UNKNOWN, "Fältet mfa_enabled saknas eller är ogiltigt.")
    if account["mfa_enabled"]:
        return result(STATUS_OK, "Aktiv administratör med MFA aktiverat.")
    return result(STATUS_DEVIATION, "Aktiv administratör utan MFA.")


def check_inactive_account(validation_result, position, reference_date):
    """Kontroll 2: Aktiva konton som inte loggat in på mer än 90 dagar ska rapporteras.

    reference_date är ett datetime.date. Behöver endast fälten active och last_login.
    """
    problem_fields = get_problem_fields(validation_result)

    def result(status, message):
        return make_result(validation_result, position, CHECK_INACTIVE, status, message)

    if "account" in problem_fields:
        return result(STATUS_UNKNOWN, "Kontot har ogiltigt format och kan inte bedömas.")

    account = validation_result["account"]

    if "active" in problem_fields:
        return result(STATUS_UNKNOWN, "Fältet active saknas eller är ogiltigt.")
    if account["active"] is False:
        return result(STATUS_NOT_APPLICABLE, "Kontot är inaktiverat.")

    if "last_login" in problem_fields:
        return result(STATUS_UNKNOWN, "Fältet last_login saknas eller är ogiltigt.")

    last_login = datetime.strptime(account["last_login"], "%Y-%m-%d").date()
    days_since_login = (reference_date - last_login).days

    if days_since_login < 0:
        return result(
            STATUS_UNKNOWN,
            f"last_login ({account['last_login']}) ligger i framtiden jämfört med referensdatumet.",
        )
    if days_since_login > MAX_DAYS_SINCE_LOGIN:
        return result(
            STATUS_DEVIATION,
            f"Senaste inloggning var för {days_since_login} dagar sedan (gräns: {MAX_DAYS_SINCE_LOGIN}).",
        )
    return result(
        STATUS_OK,
        f"Senaste inloggning var för {days_since_login} dagar sedan (gräns: {MAX_DAYS_SINCE_LOGIN}).",
    )


def run_security_checks(validation_results, reference_date):
    """Kör båda kontrollerna för alla konton och returnerar en lista med resultat."""
    results = []
    for position, validation_result in enumerate(validation_results):
        results.append(check_admin_mfa(validation_result, position))
        results.append(check_inactive_account(validation_result, position, reference_date))
    return results
