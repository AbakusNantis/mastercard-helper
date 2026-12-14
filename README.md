# Belegübersicht

Lokale Verwaltung fehlender Belege für Mastercard-Abrechnungen und Bankbewegungen. Die Daten liegen in Excel-Dateien. Die Python-Bibliothek funktioniert ohne Streamlit; die Browseroberfläche verwendet dieselben Funktionen.

## Einrichtung und Start

Voraussetzung: Python 3.12 und Poetry 2.x. Im Projektordner:

```powershell
poetry install
poetry run python -m mastercard_helper
```

Für VSCode `start.py` öffnen und den Python-Play-Button drücken oder **Belegübersicht starten** auswählen. Der Starter verwendet `.venv` im Projektordner, auch wenn VSCode einen anderen Python-Interpreter ausgewählt hat. Der Browser öffnet sich erst nach dem Serverstart. Im Terminal mit Strg+C beenden.

Poetry verwendet eine lokale `.venv` und installiert das Paket aus `src/mastercard_helper`. Nach dem Strukturumbau muss einmal `poetry install` ausgeführt werden. Es gibt keine zweite Implementierung im Projektstamm.

Ist Poetry noch nicht installiert, kann es über uv aufgerufen werden:

```powershell
uv --cache-dir .cache/uv tool run --from poetry poetry install
uv --cache-dir .cache/uv tool run --from poetry poetry run python -m mastercard_helper
```

## Tägliche Nutzung

1. Für den PDF-Import einmalig `config.example.toml` nach `config.toml` kopieren und die lokalen Pfade eintragen. Eine vorhandene `config.toml` behalten. Ohne Importkonfiguration funktionieren Bearbeitung und Export weiterhin.
2. Unter `[paths]` die Ordner `mastercard`, `kontoauszuege` und `datev_export` angeben. Der Import verarbeitet PDFs aus den ersten beiden Ordnern gemeinsam, einschließlich Unterordnern. DATEV ist eine zukünftige Eingabequelle und wird noch nicht verarbeitet. Ohne den gesamten Abschnitt `[paths]` bleibt der bisherige Eingang `data/eingang` aktiv.
3. Oben eine alphabetisch sortierte Abrechnung auswählen. Prüfhinweise mit der ursprünglichen PDF abgleichen. Eine erfolgreiche Erkennung garantiert keine korrekten Buchungsdaten.
4. Status, Person, Notiz oder Buchungsdaten bearbeiten. **Änderungen speichern** schreibt den Entwurf nach Excel. Im Feld **Betrag in EUR** speichert Return dagegen sofort nur diesen Betrag und seine Prüfbestätigung und setzt den Fokus ins nächste sichtbare EUR-Feld. Andere offene Änderungen weiterhin über den Speicherbutton sichern.
5. Unter **Fehlende Belege je Person exportieren** eine Person und die Abrechnungen auswählen. Der Export enthält ausschließlich gespeicherte Zuweisungen mit Status offen oder angefragt.

Der Status **Eigenbeleg** weist die Buchung automatisch **Bastian** zu. Solange dieser Status gesetzt ist, bleibt Bastian zuständig. Bei den übrigen Status sind Status und Person unabhängig. Erledigt ist grün; angefragt und offene Zuweisungen sind orange; offen ohne Zuweisung ist rot. Die Tabellenfelder öffnen mit einem Klick. Alle gefilterten Zeilen werden ohne inneres vertikales Scrollfenster angezeigt. Das Standarddesign ist hell.

Unter **Ansicht → Aufgaben je Person** lassen sich die Zuweisungen einer Person aus allen Abrechnungen gemeinsam anzeigen und bearbeiten. Standardmäßig erscheinen alle noch nicht erledigten Buchungen einschließlich Eigenbelegen. Statusfilter und Suche grenzen die Anzeige weiter ein; auch erledigte Buchungen und nicht zugewiesene Aufgaben sind auswählbar. Die Herkunft steht in der Spalte **Abrechnung**. **Änderungen speichern** sichert alle bearbeiteten Abrechnungen, auch bei inzwischen ausgeblendeten Buchungen oder nach einem Personenwechsel. Ein Ansichtswechsel fängt ungespeicherte Änderungen ab.

Status, Person und „Betrag in EUR“ stehen kompakt nebeneinander und bleiben beim horizontalen Scrollen links sichtbar. **✓** am Betrag bedeutet manuell geprüft und gespeichert; **○** bedeutet noch nicht geprüft. Auch den unveränderten erkannten Betrag kannst du mit Return bestätigen. Bei ungültiger Eingabe oder Speicherfehler bleibt der Fokus im Feld; am Ende der Liste bleibt er im letzten Feld.

Einzelne bereits bestätigte EUR-Beträge bleiben gespeichert, wenn du anschließend andere Entwurfsänderungen verwirfst. Eine spätere Betragsänderung ohne Return gilt wieder als ungeprüft. Originalwerte bleiben erhalten; Betragskorrekturen und Prüfbestätigungen werden in derselben vorhandenen Excel-Arbeitsmappe gespeichert.

**Alle Buchungen auf erledigt setzen** benötigt eine zusätzliche Bestätigung und betrifft die ganze ausgewählte Abrechnung, einschließlich ausgefilterter Buchungen. Personen und Notizen bleiben erhalten. Anschließend speichern; bis dahin können Änderungen verworfen werden.

Neue Personenlisten enthalten Sebastian, Henrik und Basti. **Bastian** steht zusätzlich immer als Person für Eigenbelege und andere Zuweisungen zur Verfügung. Bestehende Personenlisten und Zuweisungen werden nicht umbenannt. Weitere Personen lassen sich über die Oberfläche oder die Python-Schnittstelle ergänzen.

## Nutzung ohne Browser

```python
from pathlib import Path
from mastercard_helper import ReceiptService

service = ReceiptService(Path("data"))
for statement in service.list_statements():
    rows, issues = service.read_statement(statement["ID"])
    print(statement["Name"], service.open_count(rows), "offene Buchungen")
```

Alle fachlichen Funktionen stehen auch für Skripte und spätere KPI-Auswertungen bereit. Die Oberfläche speichert lediglich den aktuellen Entwurf in ihrer Sitzung und stellt Ergebnisse dar.

## Dokumentation

- [Python-Schnittstelle](docs/python-api.md): Bearbeiten, Filtern, Speichern, Exportieren und PDF-Import ohne Oberfläche.
- [Architektur](docs/architecture.md): Verantwortlichkeiten, Datenfluss und Ansatzpunkt für spätere KPIs.
- [Daten und Betrieb](docs/data-and-operations.md): Excel-Format, Konfiguration, Sicherung und Fehlersuche.
- [Entwicklung und Tests](docs/development.md): Paketinstallation, Prüfungen und optionale Integrationstests.
- [Bereinigungsprotokoll](docs/cleanup.md): Entfernte Altlasten und Umgang mit generierten Dateien.

Standardprüfung: `poetry run pytest`. Browser- und GPU-Tests werden ausdrücklich ausgewählt; sie gehören nicht zum normalen Testlauf. Die Anwendung ist für lokale Einzelnutzung auf `127.0.0.1` vorgesehen.
