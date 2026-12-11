# Entwicklung und Tests

## Installation und Struktur

```powershell
poetry install
poetry check
```

Poetry installiert ein bearbeitbares Paket aus `src/mastercard_helper`. Tests importieren dieses Paket, nicht Dateien aus dem Projektstamm. Es gibt keinen pytest-`pythonpath`-Behelf und keine manuelle `sys.path`-Manipulation. Python 3.12 bleibt die unterstützte Version; der Umbau aktualisiert keine GPU-Pakete.

Direkte Laufzeitabhängigkeiten sind Streamlit und openpyxl. pandas wird nicht direkt verwendet, kann aber weiterhin als Streamlit-Abhängigkeit installiert sein. pytest und Playwright liegen in der Poetry-Entwicklungsgruppe. Die GPU-Pakete gehören zur separat konfigurierten Nantislib-Umgebung.

## Standardprüfung

```powershell
poetry run pytest
```

Die Standardprüfung braucht weder private PDFs noch GPU noch einen Browser. Der Launcher-Test startet einen lokalen Server und ersetzt lediglich das Öffnen des Browsers durch eine Prüfaktion. Er beendet den Testserver wieder.

Die Worker-Anbindung wird zusätzlich als echter Unterprozess mit einer synthetischen Nantislib geprüft. Das testet Argumente, Prozessumgebung und Registrierung, ersetzt aber keinen Test der tatsächlichen GPU-Erkennung.

Die synthetischen Fixtures in `tests/conftest.py` erzeugen Excel-Arbeitsmappen mit der erwarteten Blattstruktur. Die Platzhalter-PDFs dieser Tests dienen ausschließlich Hash-/Registrierungsprüfungen und sind keine Erkennungseingaben. UI-Tests verwenden einen explizit übergebenen Service und isolierte Datenverzeichnisse; sie ersetzen keine globalen Anwendungsmodule.

Die Fachtests prüfen unter anderem IDs, Originalwerterhalt, deutsche Zahlenkorrektur, unklare unveränderte Textbeträge, Speicherfehler, gefilterte Entwürfe, Exportgrenzen und bestätigten Sammelabschluss. Ein separater Prozess verbietet Streamlit-, Nantislib- und Torch-Imports, um die Unabhängigkeit des Anwendungskerns zu prüfen.

## Browser-Test

```powershell
poetry run pytest -m browser
```

Voraussetzung ist installiertes Microsoft Edge. Playwright startet Edge ohne sichtbares Fenster. Der Test verwendet die echte Paketoberfläche mit einem temporären Projektverzeichnis; er prüft Ein-Klick-Bedienung, Scrollposition, vollständige Tabellenhöhe, helles Design, Statusfarben und Speicherung. Produktive Daten werden nicht verwendet.

Die früheren Umgebungsvariablen `RUN_BROWSER_TESTS` und `RUN_PDF_INTEGRATION` werden nicht mehr verwendet. pytest-Marker sind die einzige Auswahlkonvention.

## PDF-/GPU-Integration

```powershell
poetry run pytest -m pdf --pdf-dir "C:\pfad\zu\privaten-test-pdfs" -s
```

Dieser Test benötigt eine funktionsfähige lokale `config.toml` einschließlich Nantislib-, CUDA- und Modellumgebung. Die PDFs werden in das temporäre Testdatenverzeichnis kopiert; Originaldateien bleiben unverändert. Ohne expliziten Eingabeordner, ohne PDFs oder ohne gültige Importkonfiguration wird der Test mit einem konkreten Grund übersprungen.

Ein bestandener Test zeigt, dass die lokale Anbindung tatsächlich PDFs verarbeitet und registriert. Er beweist nicht die buchhalterische Richtigkeit aller erkannten Inhalte. Der eigentliche Erkennungsalgorithmus gehört weiterhin zur Nantislib. Der normale Testlauf bleibt vollständig von deren Installation unabhängig.

GPU-Testausgaben können private Informationen enthalten. Testverzeichnisse entsprechend schützen und nach Abschluss entfernen. Keine privaten PDFs oder daraus erzeugten Arbeitsmappen ins Repository übernehmen.

## Testverzeichnisse und Paketprüfung

Für Prüfungen, deren temporäre Dateien vollständig im Projekt liegen sollen:

```powershell
poetry run pytest --basetemp=.cache/tests
poetry run pytest -m browser --basetemp=.cache/browser-tests
poetry run pytest -m pdf --pdf-dir "C:\pfad\zu\pdfs" --basetemp=.cache/pdf-tests
poetry build
```

`--basetemp` ist ausschließlich für erzeugte Testdateien bestimmt: pytest kann dessen bisherigen Inhalt beim nächsten Lauf löschen. Deshalb niemals `data`, einen PDF-Quellordner oder einen Backupordner angeben.

Wheel und Source-Archiv müssen Worker sowie Tabellenassets enthalten. Ein Paketimport aus einem fremden Arbeitsverzeichnis darf keinen Server starten und kein Datenverzeichnis erzeugen. Nach Änderungen an `pyproject.toml` die Lock-Datei über Poetry aktualisieren und `poetry install` ausführen.

## Erweiterung um KPIs

Zuerst fachlich festlegen, welche Buchungen einfließen, welche Datums-/Betragsspalten gelten und wie Doppelzählungen vermieden werden. Anschließend reine Auswertungsfunktionen auf Basis gespeicherter Buchungen entwickeln und mit synthetischen Fällen testen. Erst danach die Darstellung in `ui` ergänzen. Fachregeln gehören nicht in Streamlit-Callbacks.
