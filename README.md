# Account Security Auditor

Ett litet Pythonprogram som läser användarkonton från en JSON-fil och letar efter två vanliga säkerhetsbrister. Resultatet visas som en tabell i terminalen.

Projektet är en examinationsuppgift i kursen *Programmering och Automation för Säkerhet*. Alla konton är simulerade.

## Kontroller

1. **Admin-MFA:** aktiva administratörer måste ha flerfaktorsautentisering (MFA).
2. **Inloggning:** aktiva konton ska ha loggat in de senaste 90 dagarna.

| Resultat | Betydelse |
|---|---|
| `godkänd` | Ingen brist hittades. |
| `AVVIKELSE` | En säkerhetsbrist hittades. |
| `ej bedömd` | Uppgifter saknas eller är ogiltiga. Räknas aldrig som godkänt. |
| `gäller ej` | Kontot är inaktiverat, eller är en vanlig användare i MFA-kontrollen. |

## Körning

Kräver Python 3.7 eller senare. Inget behöver installeras.

```powershell
python main.py            # kör programmet
python -m unittest -v     # kör testerna
```

Programmet räknar från dagens datum, så antalet avvikelser kan ändras från dag till dag. Testerna använder ett fast datum (2026-12-28).

## Filer

- `main.py`: hela programmet
- `test_main.py`: automatiserade tester
- `data/users.json`: tio simulerade konton

Ett konto ser ut så här:

```json
{
  "username": "bo_admin",
  "role": "admin",
  "active": true,
  "mfa_enabled": false,
  "last_login": "2026-12-23"
}
```

`role` är `"admin"` eller `"user"`.

## Felhantering

Om filen saknas, har ogiltig JSON eller inte innehåller en lista med konton visas ett felmeddelande och programmet avslutas med exitkod 1. Om ett enskilt konto har saknade eller felaktiga uppgifter fortsätter programmet, och kontrollen som behöver uppgiften blir `ej bedömd`.

## AI-assisterad utveckling

Projektet har utvecklats med hjälp av Claude Code, som har använts för planering, kod, tester, felsökning och granskning. Jag har inte skrivit all kod manuellt. Den första versionen blev mer avancerad än uppgiften krävde och förenklades därför, också med hjälp av Claude Code.

## Begränsningar

- Bara två säkerhetsregler kontrolleras, så ett godkänt konto kan ändå ha andra brister.
- Programmet läser bara filen och ändrar aldrig några konton.
- Dubbletter av användarnamn upptäcks inte.
