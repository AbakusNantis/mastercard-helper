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

`person_tasks(statements, drafts, person="Bastian")` führt offene Zuweisungen aus mehreren Abrechnungen zusammen. `drafts` ordnet jeder Abrechnungs-ID die vollständige Buchungsliste zu. Die Ergebnisse enthalten den Abrechnungsnamen und eine kombinierte `ID` im Format `Abrechnungs-ID:Buchungs-ID`; diese Anzeige-IDs nicht an `save_statement` übergeben. `include_completed=True` schließt erledigte Buchungen ein; `status` und `search` filtern zusätzlich. Eingabedaten bleiben unverändert.

## Bearbeiten und ausdrücklich speichern

```python
edited = service.apply_changes(rows, {
    rows[0]["ID"]: {"Status": "angefragt", "Person": "Henrik", "Notiz": "Bitte Beleg liefern"}
})
if service.has_changes(edited, rows):
    service.save_statement(statement["ID"], edited)
```

`apply_changes` gibt einen neuen Entwurf zurück und verändert die Eingabeliste nicht. Unbekannte IDs, ungültige Status, unbekannte Personen und ungültige korrigierte Zahlen führen zu `ValueError`. ID, Quellenangaben und Prüfhinweise sind nicht bearbeitbar. Die Speicherung validiert den gesamten Entwurf erneut gegen die Originalarbeitsmappe. Buchungen dürfen weder ergänzt noch entfernt werden.

Auch `Betrag in EUR geprüft` ist keine frei bearbeitbare Eingabe. Die Prüfbestätigung wird durch die gezielte Bestätigungsfunktion gesetzt.

`Person=""` entfernt eine Zuweisung. Gültige Status sind `offen`, `angefragt`, `Eigenbeleg` und `erledigt`. `Eigenbeleg` setzt die Person automatisch auf `Bastian`, sowohl bei `apply_changes` als auch beim direkten Speichern. Eine abweichende Person wird bei diesem Status überschrieben. `list_people()` enthält Bastian auch dann, wenn der Name noch nicht in der vorhandenen Personenarbeitsmappe steht. Bestehende Namen wie Basti bleiben erhalten. Datumsänderungen werden als `JJJJ-MM-TT` angegeben. Zahlenkorrekturen unterstützen Dezimalkommas und nachgestellte Vorzeichen wie `127,50 +`. Unveränderte, unklare Originalwerte bleiben erhalten und blockieren reine Statusänderungen nicht.

## EUR-Beträge einzeln bestätigen

```python
amount = service.confirm_eur_amount(statement["ID"], rows[0]["ID"], "127,50 +")
assert amount == 127.5
```

Diese Funktion liest die gespeicherte Abrechnung, prüft den Wert und speichert unter einer Schreibsperre nur `Betrag in EUR` und die Prüfbestätigung der betreffenden Buchung. Sie nimmt keinen gesamten Entwurf entgegen und speichert deshalb keine anderen offenen Änderungen. Sie ist auch bei unverändert bestätigten Beträgen wirksam. Die Abrechnung muss eine exakt so benannte EUR-Spalte besitzen; andere Betragsfelder werden nicht automatisch zugeordnet.

Leere Werte, ungültige Zahlen, unbekannte IDs und fehlende EUR-Spalten führen zu `ValueError`. Bei Datei- oder Speicherfehlern bleibt die bisherige Arbeitsmappe erhalten. Die Prüfbestätigung steht als boolesches Feld `Betrag in EUR geprüft` in den gelesenen Buchungen. Alte Dateien ohne Prüfspalte liefern `False`.

Für Oberflächen mit getrenntem Entwurf und gespeicherter Vergleichskopie kann nach erfolgreichem Schreiben `reconcile_eur_confirmation(rows, booking_id, amount)` auf beide Listen angewendet werden. Die Funktion gibt jeweils eine Kopie zurück und gleicht nur den bestätigten EUR-Betrag samt Kennzeichnung ab. Andere Felder bleiben unverändert. Spätere Änderungen eines bestätigten Betrags setzen dessen Prüfkennzeichnung wieder zurück; eine normale Gesamtspeicherung bestätigt keine Beträge automatisch.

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
if settings.paths_error:
    raise RuntimeError(settings.paths_error)

job = service.import_pdfs(
    settings.pdf_import,
    input_dirs=settings.paths.input_dirs if settings.paths else None,
)  # Wartet auf das Ende des Auftrags.
running, log = job.snapshot()
print(log)
```

`background=True` startet denselben Auftrag in einem Hintergrundthread; `snapshot()` liefert dessen Laufstatus und Protokoll. Ein Hintergrundauftrag muss in einem weiterlaufenden Prozess leben. Wird der Hauptprozess beendet, ist kein dauerhaft laufender Importdienst garantiert.

`input_dirs` akzeptiert mehrere Verzeichnisse, die rekursiv durchsucht werden. Ohne Parameter wird aus Kompatibilitätsgründen `service.inbox` verwendet. Bei geladenen `[paths]` liefert `settings.paths.input_dirs` ausschließlich Mastercard und Kontoauszüge; `settings.paths.datev_export` steht getrennt für zukünftige DATEV-Verarbeitung bereit. Die Einstellungen werden nicht implizit innerhalb des Service geladen.

Dateifehler werden pro PDF protokolliert, damit weitere Dateien verarbeitet werden. Auch beim synchronen Import deshalb das Protokoll auf `FEHLER` prüfen. Die Registrierung einer bereits mit Nantislib erzeugten Arbeitsmappe ist separat über `register_import(pdf_path, workbook_path)` möglich; diese Funktion benötigt keine GPU.

## Fehler und Grenzen

Fachlich ungültige Eingaben führen zu `ValueError`; gesperrte oder nicht lesbare Dateien können `OSError` beziehungsweise `PermissionError` auslösen. Eine fehlgeschlagene Speicherung ersetzt die bestehende Arbeitsmappe nicht. Entwürfe bleiben im aufrufenden Programm erhalten. Excel-Dateien nicht gleichzeitig außerhalb der Anwendung verändern.

Die öffentliche Schnittstelle ist `ReceiptService`. `service.store` ist der interne Dateiadapter und für Anwendungsskripte nicht erforderlich. Seine Methoden dienen Implementierung und gezielten Dateiformattests, nicht einem zweiten fachlichen API.
