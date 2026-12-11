# Python-Schnittstelle

Die Beispiele laufen nach `poetry install` mit `poetry run python`. Sie benötigen keine Streamlit-Sitzung und keine GPU, solange keine PDF-Erkennung aufgerufen wird.

## Service und Datenverzeichnis

```python
from pathlib import Path
from mastercard_helper import ReceiptService

service = ReceiptService(Path("data"))
statements = service.list_statements()
people = service.list_people()
```

Das Datenverzeichnis wird bei Bedarf initialisiert; diese Konstruktion ist also ein ausdrücklicher Dateizugriff. Ein reines `import mastercard_helper` hat keine solchen Nebenwirkungen. Relative Datenverzeichnisse beziehen sich beim Erzeugen des Service auf das aktuelle Arbeitsverzeichnis und werden anschließend absolut gespeichert.

`list_statements()` liefert alphabetisch sortierte Datensätze mit `ID`, `Name`, `SHA256` und `Quelldatei`. Buchungen besitzen ihre jeweiligen Originalspalten sowie `ID`, `Status`, `Person` und `Notiz`. Es gibt noch kein vereinheitlichtes Finanzschema über alle Banken hinweg.

## Lesen und Filtern

```python
statement = statements[0]  # Nur wenn mindestens eine Abrechnung existiert.
rows, issues = service.read_statement(statement["ID"])
requested = service.filter_bookings(rows, status="angefragt", person="Henrik")
unassigned = service.filter_bookings(rows, person="")
matching = service.filter_bookings(rows, search="hotel")
```

Bei Filtern bedeutet `None` keine Einschränkung; `person=""` wählt Buchungen ohne Zuweisung. Die Suche ignoriert Groß-/Kleinschreibung. Filterergebnisse sind Kopien, keine versteckten Änderungen an den Eingabedaten. `read_statement` liefert gespeicherte Werte einschließlich Korrekturen und die Prüfhinweise der Erkennung. Es bestätigt deren Richtigkeit nicht.

## Bearbeiten und ausdrücklich speichern

```python
edited = service.apply_changes(rows, {
    rows[0]["ID"]: {"Status": "angefragt", "Person": "Henrik", "Notiz": "Bitte Beleg liefern"}
})
if service.has_changes(edited, rows):
    service.save_statement(statement["ID"], edited)
```

`apply_changes` gibt einen neuen Entwurf zurück und verändert die Eingabeliste nicht. Unbekannte IDs, ungültige Status, unbekannte Personen und ungültige korrigierte Zahlen führen zu `ValueError`. ID, Quellenangaben und Prüfhinweise sind nicht bearbeitbar. Die Speicherung validiert den gesamten Entwurf erneut gegen die Originalarbeitsmappe. Buchungen dürfen weder ergänzt noch entfernt werden.

`Person=""` entfernt eine Zuweisung. Gültige Status sind `offen`, `angefragt` und `erledigt`. Datumsänderungen werden als `JJJJ-MM-TT` angegeben. Zahlenkorrekturen unterstützen Dezimalkommas und nachgestellte Vorzeichen wie `127,50 +`. Unveränderte, unklare Originalwerte bleiben erhalten und blockieren reine Statusänderungen nicht.

## Sammelabschluss und Personen

```python
done = service.complete_all(edited)
assert service.open_count(done) == 0
service.save_statement(statement["ID"], done)

service.add_person("Anna")
service.rename_statement(statement["ID"], "Mastercard November 2026")
```

Der Sammelabschluss arbeitet auf der übergebenen vollständigen Buchungsliste, bewahrt Personen und Notizen und speichert nicht selbst. Die Oberfläche fragt vorher nach. Skripte sind für ihre eigenen Bestätigungen verantwortlich. Änderungen an Personen und Listennamen werden hingegen sofort gespeichert.

## Excel-Ausgabe

```python
selected = [entry["ID"] for entry in service.list_statements()]
content, count = service.export_missing_receipts("Henrik", selected)
Path("fehlende_belege_henrik.xlsx").write_bytes(content)

original_and_tracking = service.workbook_bytes(statement["ID"])
```

Der Export liest gespeicherte Arbeitsmappen, keine ungespeicherten Entwürfe. Er enthält zugewiesene Buchungen mit Status offen oder angefragt samt Abrechnungsname. `workbook_bytes` liefert die vollständige bestehende Arbeitsmappe einschließlich Originalwerten und Bearbeitungsdaten.

## PDF-Import ohne Oberfläche

```python
from mastercard_helper.config import load_settings

settings = load_settings(Path.cwd())
if settings.pdf_import is None:
    raise RuntimeError(settings.import_error)

job = service.import_pdfs(settings.pdf_import)  # Wartet auf das Ende des Auftrags.
running, log = job.snapshot()
print(log)
```

`background=True` startet denselben Auftrag in einem Hintergrundthread; `snapshot()` liefert dessen Laufstatus und Protokoll. Ein Hintergrundauftrag muss in einem weiterlaufenden Prozess leben. Wird der Hauptprozess beendet, ist kein dauerhaft laufender Importdienst garantiert.

Dateifehler werden pro PDF protokolliert, damit weitere Dateien verarbeitet werden. Auch beim synchronen Import deshalb das Protokoll auf `FEHLER` prüfen. Die Registrierung einer bereits mit Nantislib erzeugten Arbeitsmappe ist separat über `register_import(pdf_path, workbook_path)` möglich; diese Funktion benötigt keine GPU.

## Fehler und Grenzen

Fachlich ungültige Eingaben führen zu `ValueError`; gesperrte oder nicht lesbare Dateien können `OSError` beziehungsweise `PermissionError` auslösen. Eine fehlgeschlagene Speicherung ersetzt die bestehende Arbeitsmappe nicht. Entwürfe bleiben im aufrufenden Programm erhalten. Excel-Dateien nicht gleichzeitig außerhalb der Anwendung verändern.

Die öffentliche Schnittstelle ist `ReceiptService`. `service.store` ist der interne Dateiadapter und für Anwendungsskripte nicht erforderlich. Seine Methoden dienen Implementierung und gezielten Dateiformattests, nicht einem zweiten fachlichen API.
