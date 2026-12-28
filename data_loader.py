"""Läser in och validerar användardata från en JSON-fil."""

import json
from datetime import datetime

VALID_ROLES = ["admin", "user"]


class DataLoadError(Exception):
    """Fel vid inläsning av data. Ska aldrig tolkas som ett godkänt resultat."""


def load_users(path):
    """Läser en JSON-fil (UTF-8, med eller utan BOM) och returnerar innehållet som en lista.

    Kastar DataLoadError med ett begripligt meddelande om något går fel.
    """
    try:
        with open(path, "r", encoding="utf-8-sig") as file:
            data = json.load(file)
    except FileNotFoundError:
        raise DataLoadError(f"Filen hittades inte: {path}")
    except json.JSONDecodeError as error:
        raise DataLoadError(
            f"Filen {path} innehåller ogiltig JSON "
            f"(rad {error.lineno}, kolumn {error.colno}): {error.msg}"
        )
    except UnicodeDecodeError:
        raise DataLoadError(f"Filen {path} är inte giltig UTF-8.")
    except OSError as error:
        raise DataLoadError(f"Filen {path} kunde inte läsas: {error}")

    if not isinstance(data, list):
        raise DataLoadError(
            f"Filen {path} måste innehålla en lista på översta nivån, "
            f"men innehåller {type(data).__name__}."
        )
    return data


def is_valid_date(text):
    """Returnerar True om text är ett giltigt datum i formatet YYYY-MM-DD."""
    if not isinstance(text, str) or len(text) != 10:
        return False
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def make_problem(field, message):
    """Skapar ett valideringsproblem: vilket fält det gäller och vad som är fel."""
    return {"field": field, "message": message}


def validate_account(account):
    """Validerar ett konto.

    Returnerar en dictionary:
        {"account": <kontot>, "problems": [{"field": ..., "message": ...}, ...]}
    Tom problems-lista betyder att inga valideringsproblem hittades.
    Kontot tas aldrig bort, även om det har problem.
    """
    problems = []

    if not isinstance(account, dict):
        problems.append(make_problem("account", "Kontot är inte en dictionary"))
        return {"account": account, "problems": problems}

    username = account.get("username")
    if "username" not in account:
        problems.append(make_problem("username", "Saknas"))
    elif not isinstance(username, str) or username.strip() == "":
        problems.append(make_problem("username", "Måste vara en icke-tom sträng"))

    if "role" not in account:
        problems.append(make_problem("role", "Saknas"))
    elif account["role"] not in VALID_ROLES:
        problems.append(make_problem("role", 'Måste vara "admin" eller "user"'))

    if "active" not in account:
        problems.append(make_problem("active", "Saknas"))
    elif not isinstance(account["active"], bool):
        problems.append(make_problem("active", "Måste vara true eller false"))

    if "mfa_enabled" not in account:
        problems.append(make_problem("mfa_enabled", "Saknas"))
    elif not isinstance(account["mfa_enabled"], bool):
        problems.append(make_problem("mfa_enabled", "Måste vara true eller false"))

    if "last_login" not in account:
        problems.append(make_problem("last_login", "Saknas"))
    elif not is_valid_date(account["last_login"]):
        problems.append(
            make_problem("last_login", "Måste vara ett giltigt datum (YYYY-MM-DD)")
        )

    return {"account": account, "problems": problems}


def validate_accounts(accounts):
    """Validerar alla konton i en lista och returnerar en lista med resultat."""
    results = []
    for account in accounts:
        results.append(validate_account(account))
    return results
