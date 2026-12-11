# Bereinigungsprotokoll – 11.12.2026

## Ausgangslage

Die Implementierung lag als lose Python-Module im Projektstamm neben Konfiguration und Tests. Tests griffen direkt auf diese Dateien zu. UI-Tests ersetzten global die Store-Klasse; der Browser-Test schrieb eine temporäre Wrapper-Anwendung mit manuellen Importpfaden. Filterung und Sammelabschluss standen in Streamlit.

Die Analyse fand keinen produktiven `data`-Ordner. `prototype-data` war leer. Unter `.cache` lagen ältere synthetische Testdateien und Ergebnisse früherer PDF-Integrationstests. Diese Ergebnisse sind kein Ersatz für einen produktiven Arbeitsbestand.

## Entfernt oder ersetzt

| Bisher | Jetzt / Begründung |
| --- | --- |
| Implementierungsmodule im Projektstamm | Ein installiertes Paket unter `src`; keine parallelen Altmodule |
| `table_assets` im Projektstamm | Als Assets im UI-Paket ausgeliefert |
| Umfangreiche generische `.gitignore`-Vorlage | Kurze Regeln für tatsächlich relevante Dateien |
| Persönliche Pfade als versionierte Konfiguration | Lokale ignorierte `config.toml`, neutrale versionierte Vorlage |
| Doppelte Datumsumwandlung in der UI | Einmalige Umwandlung beim Zusammenführen gespeicherter Buchungen |
| PDF-Konfiguration in Importer und Worker | Einmal laden, explizit weiterreichen |
| Eigener Fachcode in Streamlit | Gemeinsame Domain-/Service-Funktionen |
| Direkte pandas-Verwendung | Datensatzlisten für die Darstellung; pandas bleibt gegebenenfalls transitiv installiert |
| Globale Store-Ersetzung und Test-Wrapperdateien | Explizite Testservices beziehungsweise temporäres Projektverzeichnis |
| Testauswahl über mehrere Umgebungsvariablen | pytest-Marker `browser` und `pdf` |
| Leerer `prototype-data`-Ordner | Expliziter lokaler PDF-Testordner über `--pdf-dir` |

Die alten Cache-Unterordner `browser-regression`, `integration`, `tests`, `tests-amounts`, `tests-amounts-final`, `tests-bulk-sorted`, `tests-complete-all`, `tests-dropdown`, `tests-dropdown-final`, `tests-final` und `tests-height-colors` werden entfernt. Ebenso werden alte pytest-Caches und Python-Bytecode bereinigt. Neue Prüfungen können wieder entsprechende generierte Dateien erzeugen.

## Bewusst erhalten

- Alle bisherigen Benutzerfunktionen. Es gab keinen belastbaren Grund, Import, Filter, Korrekturen, Zuweisungen, Personenexport oder Sammelabschluss zu entfernen.
- Die eigene HTML-Tabelle: Sie erfüllt die gewünschte Ein-Klick-Bedienung, Statusfarben und stabile Ansicht.
- Excel-Sperre, atomare Speicherung, stabile IDs und Originalwertblätter: Das sind Schutzmechanismen, keine entbehrlichen Altlasten.
- `.venv`, `poetry.lock` und zunächst `.cache/uv`. Im Werkzeugcache liegt derzeit auch der verwendete Poetry-Aufruf.
- Vorhandene lokale `config.toml` und alle gegebenenfalls wieder vorhandenen produktiven Arbeitsdaten. Der Umbau rekonstruiert keine Daten aus Testausgaben.
- Ein optionaler echter PDF-Integrationstest. Das Fehlen privater Eingaben wird jetzt ausdrücklich erklärt.

## Künftige Wartung

`data` und lokale Konfiguration sichern. Testdateien nur in ausdrücklich dafür vorgesehenen temporären Verzeichnissen erzeugen. `.pytest_cache`, `__pycache__`, `build`, `dist` und erzeugte Testläufe sind neu erzeugbar. Vor dem Entfernen von `.cache/uv` sicherstellen, dass Poetry anderweitig verfügbar ist oder der Werkzeugcache neu geladen werden darf. `.venv` kann mit Poetry neu erstellt werden, muss für eine normale Bereinigung aber nicht entfernt werden.

Für den aktuellen Stand gelten die ausgeführten Tests; spätere Testläufe können die Anzahl und Existenz generierter Dateien verändern. Private PDF-Testeingaben werden nicht zentral im Repo aufbewahrt.

## Abnahme des Umbaus

Die Standardprüfung, der separate Edge-Browser-Test, `poetry check` und der Paketbau wurden ausgeführt. Die unabhängige Python-Nutzung wird ohne erlaubten Streamlit-Import geprüft. Ein gebautes Wheel wurde zusätzlich in einem getrennten Testverzeichnis installiert und von dort auf Importverhalten und Paketressourcen geprüft. Der echte PDF-/GPU-Test wurde mangels expliziter lokaler PDF-Eingaben mit einem erklärten Skip beendet.
