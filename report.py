"""Skapar och skriver ut säkerhetsrapporten i terminalen.

Rapporten gör inga kontroller och läser inga filer. Den får färdiga resultat från
data_loader.validate_accounts() och account_checks.run_security_checks().
"""

from account_checks import (
    CHECK_ADMIN_MFA,
    CHECK_INACTIVE,
    STATUS_DEVIATION,
    STATUS_NOT_APPLICABLE,
    STATUS_OK,
    STATUS_UNKNOWN,
)

REPORT_NAME = "Account Security Auditor"
LINE = "=" * 60
THIN_LINE = "-" * 60

CHECK_NAMES = {
    CHECK_ADMIN_MFA: "Administratör utan MFA",
    CHECK_INACTIVE: "Användarkonto inaktivt längre än 90 dagar",
}


def account_label(username, position):
    """Returnerar hur kontot ska visas i rapporten.

    Saknas ett giltigt username visas kontots position. Positionen i datan börjar
    på 0, men i rapporten visas position + 1 eftersom människor räknar från 1.
    """
    if isinstance(username, str) and username.strip() != "":
        return username
    return f"(användarnamn saknas, konto nr {position + 1} i filen)"


def validation_label(validation_result, position):
    """Returnerar kontots visningsnamn utifrån ett valideringsresultat."""
    account = validation_result["account"]
    username = None
    if isinstance(account, dict):
        username = account.get("username")
    return account_label(username, position)


def summarize_results(validation_results, check_results):
    """Räknar ihop resultaten och returnerar en dictionary med antal."""
    summary = {
        "accounts": len(validation_results),
        "check_results": len(check_results),
        STATUS_OK: 0,
        STATUS_DEVIATION: 0,
        STATUS_UNKNOWN: 0,
        STATUS_NOT_APPLICABLE: 0,
        "validation_problems": 0,
    }
    for result in check_results:
        summary[result["status"]] += 1
    for validation_result in validation_results:
        summary["validation_problems"] += len(validation_result["problems"])
    return summary


def format_check_result(result):
    """Formaterar ett kontrollresultat som några rader text."""
    lines = [
        f"Användare: {account_label(result['username'], result['position'])}",
        f"Kontroll: {CHECK_NAMES.get(result['check'], result['check'])}",
        f"Status: {result['status'].upper()}",
        f"Beskrivning: {result['message']}",
    ]
    return "\n".join(lines)


def format_section(title, check_results, status, empty_text):
    """Formaterar en rubrik följd av alla resultat med en viss status."""
    lines = [THIN_LINE, title, THIN_LINE]
    matching = [r for r in check_results if r["status"] == status]
    if len(matching) == 0:
        lines.append(empty_text)
    for result in matching:
        lines.append("")
        lines.append(format_check_result(result))
    return "\n".join(lines)


def format_validation_section(validation_results):
    """Formaterar alla valideringsproblem. Visas separat från säkerhetsresultaten."""
    lines = [THIN_LINE, "VALIDERINGSPROBLEM (fel i indata, inte säkerhetsavvikelser)", THIN_LINE]
    found = False
    for position, validation_result in enumerate(validation_results):
        for problem in validation_result["problems"]:
            found = True
            lines.append("")
            lines.append(f"Användare: {validation_label(validation_result, position)}")
            lines.append(f"Fält: {problem['field']}")
            lines.append(f"Problem: {problem['message']}")
    if not found:
        lines.append("Inga valideringsproblem hittades.")
    return "\n".join(lines)


def format_summary_section(summary):
    """Formaterar sammanfattningen med antal och en slutsats."""
    lines = [
        THIN_LINE,
        "SAMMANFATTNING",
        THIN_LINE,
        f"Analyserade användarkonton:  {summary['accounts']}",
        f"Genomförda kontrollförsök:   {summary['check_results']}",
        "  (varje konto får två kontrollresultat, så antalet resultat",
        "   är inte samma sak som antalet användarkonton)",
        "",
        f"Godkända (godkand):             {summary[STATUS_OK]}",
        f"Säkerhetsavvikelser (avvikelse): {summary[STATUS_DEVIATION]}",
        f"Ej bedömbara (ej_bedomt):        {summary[STATUS_UNKNOWN]}",
        f"Ej tillämpliga (ej_tillamplig):  {summary[STATUS_NOT_APPLICABLE]}",
        f"Valideringsproblem:              {summary['validation_problems']}",
        "",
        "Slutsats:",
    ]
    lines.extend(build_conclusion(summary))
    return "\n".join(lines)


def build_conclusion(summary):
    """Returnerar slutsatsen som en lista med rader. Ej bedömbart räknas aldrig som godkänt."""
    if summary["check_results"] == 0:
        return ["  Inga konton analyserades. Ingen bedömning kan göras."]

    lines = []
    if summary[STATUS_DEVIATION] > 0:
        lines.append(f"  {summary[STATUS_DEVIATION]} säkerhetsavvikelse(r) hittades och bör åtgärdas.")
    if summary[STATUS_UNKNOWN] > 0:
        lines.append(
            f"  {summary[STATUS_UNKNOWN]} kontroll(er) kunde inte bedömas på grund av "
            "saknad eller ogiltig information. De är INTE godkända."
        )
    if len(lines) == 0:
        lines.append("  Inga avvikelser hittades och alla tillämpliga kontroller kunde bedömas.")
    return lines


def build_security_report(data_file, reference_date, validation_results, check_results):
    """Bygger hela rapporten som en textsträng."""
    summary = summarize_results(validation_results, check_results)

    header = [
        LINE,
        REPORT_NAME.upper(),
        LINE,
        f"Datafil:          {data_file}",
        f"Referensdatum:    {reference_date.isoformat()}",
        f"Analyserade konton: {summary['accounts']}",
        "Genomförda kontroller:",
        f"  1. {CHECK_NAMES[CHECK_ADMIN_MFA]} (aktiva administratörer måste ha MFA)",
        f"  2. {CHECK_NAMES[CHECK_INACTIVE]} (mer än 90 dagar = avvikelse)",
    ]

    sections = [
        "\n".join(header),
        format_section("SÄKERHETSAVVIKELSER", check_results, STATUS_DEVIATION, "Inga säkerhetsavvikelser hittades."),
        format_section(
            "EJ BEDÖMBARA KONTROLLER (saknad eller ogiltig information)",
            check_results,
            STATUS_UNKNOWN,
            "Alla tillämpliga kontroller kunde bedömas.",
        ),
        format_validation_section(validation_results),
        format_section("GODKÄNDA KONTROLLER", check_results, STATUS_OK, "Inga kontroller var godkända."),
        format_section(
            "EJ TILLÄMPLIGA KONTROLLER",
            check_results,
            STATUS_NOT_APPLICABLE,
            "Alla kontroller var tillämpliga.",
        ),
        format_summary_section(summary),
        LINE,
    ]
    return "\n\n".join(sections)


def print_security_report(data_file, reference_date, validation_results, check_results):
    """Skriver ut säkerhetsrapporten i terminalen."""
    print(build_security_report(data_file, reference_date, validation_results, check_results))
