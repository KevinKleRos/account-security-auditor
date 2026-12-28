# Account Security Auditor

## 1. Projektbeskrivning

Account Security Auditor är ett litet Pythonprogram som granskar användarkonton och hittar enkla säkerhetsbrister. Programmet läser en lista med konton från en JSON-fil, kör två säkerhetskontroller och skriver ut en rapport i terminalen.

Problemet som programmet tittar på är vanligt i verkliga miljöer: administratörskonton som saknar flerfaktorsautentisering (MFA) och konton som ingen använder längre men som fortfarande är aktiva. Båda ökar risken för intrång.

Projektet har utvecklats som en examinationsuppgift i kursen *Programmering och Automation för Säkerhet*. **Programmet använder bara simulerade användarkonton**. Inga riktiga personer, system eller lösenord finns med.

## 2. Säkerhetskontroller

Varje konto får ett resultat per kontroll (alltså två resultat per konto).

### Kontroll 1: Administratör utan MFA (`admin_mfa`)

Aktiva administratörskonton måste ha MFA aktiverat.

- **Avvikelse:** kontot är aktivt, har rollen `admin` och `mfa_enabled` är `false`.
- **Godkänt:** kontot är aktivt, har rollen `admin` och `mfa_enabled` är `true`.
- **Ej tillämplig:** kontot är inaktiverat eller har rollen `user`.

### Kontroll 2: Inaktivt konto (`inaktivt_konto`)

Aktiva konton som inte har loggat in på mer än 90 dagar ska rapporteras. Dagar räknas från `last_login` till referensdatumet (som standard dagens datum).

- **Avvikelse:** 91 dagar eller mer sedan senaste inloggning.
- **Godkänt:** 0 till och med 90 dagar. Exakt 90 dagar är alltså godkänt.
- **Ej bedömt:** `last_login` ligger i framtiden jämfört med referensdatumet.
- **Ej tillämplig:** kontot är inaktiverat.

Kontrollen gäller alla aktiva konton, även administratörer.

## 3. Projektstruktur

```
account-security-auditor/
├── main.py                    Startpunkt. Läser data, kör kontrollerna och skriver ut rapporten.
├── data_loader.py             Läser JSON-filen och validerar varje konto.
├── account_checks.py          De två säkerhetskontrollerna och statusvärdena.
├── report.py                  Bygger och skriver ut rapporten.
├── data/
│   └── users.json             Simulerade användarkonton (10 st).
├── tests/
│   └── test_account_checks.py Automatiserade tester (unittest).
├── README.md                  Den här filen.
└── .gitignore                 Filer som Git ska ignorera (t.ex. __pycache__).
```

## 4. Systemkrav

- Python 3.
- Inga externa Pythonbibliotek behövs. Bara standardbiblioteket används.
- Programmet kan köras i VS Code eller i en terminal.

## 5. Installation och körning

Ingen installation behövs. Öppna PowerShell och gå till projektmappen:

```powershell
cd D:\Python\account-security-auditor
```

(I VS Code: välj *File > Open Folder* och öppna mappen, och öppna sedan en terminal.)

Starta programmet:

```powershell
python main.py
```

Kör de automatiserade testerna:

```powershell
python -m unittest discover -s tests -v
```

**Observera:** `python main.py` använder *dagens datum* som referensdatum. Resultaten för `users.json` som beskrivs i det här dokumentet gäller referensdatumet **2026-12-28**. Kör du programmet ett annat datum kan antalet avvikelser bli ett annat, eftersom inaktiviteten räknas från dagens datum. Testerna använder alltid 2026-12-28 och påverkas inte av dagens datum.

## 6. Dataformat

Datafilen `data/users.json` innehåller en **lista** med konton. Varje konto är ett objekt med fem fält:

| Fält | Typ | Betydelse |
|---|---|---|
| `username` | text (inte tom) | Kontots användarnamn. |
| `role` | text: `"admin"` eller `"user"` | Kontots roll. Skiftlägeskänsligt. |
| `active` | `true` eller `false` | Om kontot är aktivt eller inaktiverat. |
| `mfa_enabled` | `true` eller `false` | Om MFA är aktiverat. |
| `last_login` | text i formatet `YYYY-MM-DD` | Datum för senaste inloggning, utan klockslag. |

Exempel med ett simulerat konto:

```json
[
  {
    "username": "bo_admin",
    "role": "admin",
    "active": true,
    "mfa_enabled": false,
    "last_login": "2026-12-23"
  }
]
```

Filen ska vara UTF-8 (med eller utan BOM). Värdena `true` och `false` ska skrivas som JSON-värden, inte som text (`"true"` räknas som fel).

## 7. Resultat och statusvärden

Varje kontroll ger ett av fyra statusvärden:

| Status | Betydelse |
|---|---|
| `godkand` | Kontrollen gällde kontot och inget fel hittades. |
| `avvikelse` | Kontrollen gällde kontot och en säkerhetsbrist hittades. |
| `ej_bedomt` | Kontrollen gällde kanske kontot, men uppgifterna saknas eller är ogiltiga, så ett svar kan inte ges. |
| `ej_tillamplig` | Kontrollen gäller inte kontot (t.ex. inaktiverat konto eller en vanlig användare i MFA-kontrollen). |

**Varför `ej_bedomt` aldrig är godkänt:** Om ett fält saknas eller är fel vet vi inte om kontot är säkert. Att räkna det som godkänt skulle ge en falsk känsla av trygghet. Därför visas ej bedömbara kontroller i en egen sektion i rapporten, och slutsatsen säger uttryckligen att de *inte* är godkända.

Rapporten innehåller sektioner för säkerhetsavvikelser, ej bedömbara kontroller, valideringsproblem, godkända kontroller, ej tillämpliga kontroller och en sammanfattning med antal och slutsats.

Med `data/users.json` och referensdatum 2026-12-28 är resultatet: 10 konton, 20 kontrollresultat, 8 godkända, 2 avvikelser (`bo_admin` utan MFA och `erik_91dagar` inaktiv), 2 ej bedömbara, 8 ej tillämpliga och 2 valideringsproblem.

## 8. Felhantering

Programmet har två nivåer av felhantering.

**Filfel (analysen avbryts).** Då skrivs ett felmeddelande på svenska ut, ingen rapport skrivs och programmet avslutas med exitkod 1. Detta gäller:

- **Saknad fil:** "Filen hittades inte".
- **Ogiltig JSON:** meddelandet anger rad och kolumn.
- **Ogiltig UTF-8:** "inte giltig UTF-8".
- **Fel toppnivå:** filen måste innehålla en lista, inte till exempel ett objekt.
- **Filen kan inte läsas** av annat skäl (t.ex. om sökvägen är en mapp).

Alla dessa ger felet `DataLoadError`.

**Kontofel (analysen fortsätter).** Varje konto valideras, och problem visas i rapportens avsnitt om valideringsproblem. Kontot tas aldrig bort. Kontrollerna som beror på ett felaktigt fält får status `ej_bedomt`:

- **Felaktiga datatyper:** till exempel `"active": "false"` (text i stället för `false`) eller `mfa_enabled: null`.
- **Saknade obligatoriska fält:** alla fem fälten krävs.
- **Ogiltiga datum:** till exempel `2026-13-45`, eller ett datum med klockslag.
- **Konton som inte är objekt:** till exempel `null` eller en text i listan.
- **Ogiltig `role`:** till exempel `"Admin"`.

En kontroll använder bara de fält den behöver. Saknas till exempel `mfa_enabled` kan inaktivitetskontrollen fortfarande köras för kontot.

**UTF-8 med BOM stöds.** Filer som sparats med BOM (vilket vissa Windowsprogram gör) läses som vanligt.

## 9. Testning

Testerna använder Pythons inbyggda `unittest`. Det finns **37 automatiserade tester** i `tests/test_account_checks.py`.

Teststrategi:

- **Fast referensdatum 2026-12-28** används i alla tester, så resultaten beror inte på dagens datum.
- **Gränsvärden:** 89, 90 och 91 dagar testas, liksom inloggning på själva referensdatumet (0 dagar) och ett framtida datum.
- **Felaktig information:** fel datatyper, ogiltiga värden, saknade fält, konton som inte är objekt, tom lista, fel toppnivå i JSON och ogiltig UTF-8.
- **Regressionstester** kör hela `data/users.json` och kontrollerar antal, vilka konton som har avvikelse eller är ej bedömbara och vilka fält som har valideringsproblem. Statusantalen räknas direkt från resultaten, oberoende av rapportens egen sammanfattning.
- **Oberoende tester:** varje test skapar egna konton. Tester som behöver filer använder `tempfile`, och `data/users.json` ändras aldrig.
- **Helhet:** `main()` testas med saknad fil (exitkod 1, ingen rapport) och giltig fil (exitkod 0), och rapporten testas för ej bedömbara kontroller.

Representativa testfall. Alla tester nedan kördes med `python -m unittest discover -s tests -v` och gav `ok`. Hela sviten gav `Ran 37 tests – OK`.

| Testfall | Vad som testas | Förväntat resultat | Faktiskt resultat | Status |
|---|---|---|---|---|
| `test_1` | Aktiv admin utan MFA | `avvikelse` | `avvikelse` | Godkänt |
| `test_2` | Aktiv admin med MFA | `godkand` | `godkand` | Godkänt |
| `test_3` | 91 dagar sedan inloggning | `avvikelse` | `avvikelse` | Godkänt |
| `test_4` | Exakt 90 dagar sedan inloggning | `godkand` | `godkand` | Godkänt |
| `test_5` | 89 dagar sedan inloggning | `godkand` | `godkand` | Godkänt |
| `test_7` | Ogiltigt `last_login` (t.ex. `2026-13-45`) | `ej_bedomt` | `ej_bedomt` | Godkänt |
| `test_8` | Framtida `last_login` | `ej_bedomt` | `ej_bedomt` | Godkänt |
| `test_9` | Inaktiverat konto, båda kontrollerna | `ej_tillamplig` | `ej_tillamplig` | Godkänt |
| `test_10` | Saknad JSON-fil | `DataLoadError` | `DataLoadError` | Godkänt |
| `test_11` | Ogiltig JSON | `DataLoadError` | `DataLoadError` | Godkänt |
| `test_20` | Ogiltig UTF-8 | `DataLoadError` | `DataLoadError` | Godkänt |
| `test_25` | JSON med UTF-8 BOM | Innehållet läses oförändrat | Innehållet oförändrat | Godkänt |
| `test_12a`–`12f` | Regression mot `users.json` | 10 konton, 20 resultat, 8 godkända, 2 avvikelser, 2 ej bedömbara, 8 ej tillämpliga, 2 valideringsproblem | Som förväntat | Godkänt |

## 10. AI-assisterad utveckling

Projektet har utvecklats med hjälp av AI-verktyget Claude Code. Jag har inte skrivit all kod manuellt. Claude Code har använts som stöd för:

- **Planering:** upplägg av filer, funktioner och statusvärden.
- **Kodutveckling:** programkod och tester.
- **Felsökning:** att undersöka varför något inte fungerade som förväntat.
- **Testutveckling:** testfall, gränsvärden och regressionstester.
- **Kodgranskning:** en kritisk genomgång av hela projektet, där gränsfall provkördes.

Koden och testerna har körts och kontrollerats. Git-historiken ser ut så här: den första committen innehåller den ursprungliga fungerande implementationen med tester. De följande commits dokumenterar förbättrade tester, stöd för JSON med BOM och dokumentation.

Kodgranskningen ledde konkret till tre förbättringar:

1. **Förbättrade regressionstester.** Granskningen visade att det första regressionstestet delvis räknade med programmets egen sammanfattningsfunktion och inte kontrollerade *vilka* konton som fick vilket resultat. Det byttes mot tester som räknar direkt från resultaten och kontrollerar exakta konton och fält.
2. **Stöd för UTF-8 BOM.** Granskningen visade att en JSON-fil med BOM avvisades med ett felmeddelande. Filen läses nu med `utf-8-sig`.
3. **Fler automatiserade tester.** Testsviten utökades från 14 till 35 tester och senare till 37, med bland annat gränsfall för felaktiga datatyper, ogiltig `role`, konton som inte är objekt, tom användarlista, fel toppnivå i JSON, ogiltig UTF-8 och `main()`.

## 11. Begränsningar

- Programmet använder **simulerade konton**. Det finns ingen koppling till riktiga användarsystem.
- Programmet **ändrar aldrig** några användarkonton. Det läser bara en fil.
- Bara **två säkerhetsregler** granskas. Ett konto som får bara `godkand` kan ändå ha andra säkerhetsproblem.
- Datum hanteras **utan klockslag och tidszoner**. Ett datum med klockslag blir ogiltigt (`ej_bedomt`).
- **Dubblerade användarnamn identifieras inte.** Då kan rapporten visa flera rader med samma namn.
- **Exitkod 0 betyder att analysen genomfördes**, inte att alla konton är säkra. Avvikelser ger också exitkod 0. Exitkod 1 betyder att analysen inte kunde genomföras (filfel).
- En **tom användarlista** ger ingen säkerhetsbedömning. Rapporten säger då att ingen bedömning kan göras och inte att allt är säkert.
- Sökvägen till datafilen och referensdatumet kan inte anges från kommandoraden. `python main.py` läser alltid `data/users.json` och använder dagens datum.
- Mycket djupt nästlad JSON (hundratusentals nivåer) hanteras inte och ger ett Pythonfel. Det är inte relevant för vanliga filer.

## 12. Möjlig vidareutveckling

Detta är idéer för framtiden. **Inget av det finns i programmet idag.**

- Fler säkerhetskontroller, till exempel lösenordsålder eller överflödiga administratörsrättigheter.
- Identifiering av dubblerade användarnamn.
- Export av rapporten till JSON eller CSV.
- Val av datafil och referensdatum från kommandoraden.
- Integration med ett användarsystem (som skulle kräva extra hänsyn till säkerhet och behörigheter).
- Olika exitkoder för "inga avvikelser" och "avvikelser hittades", så att programmet kan användas i automatiserade flöden.
