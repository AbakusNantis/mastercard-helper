# Architektur

## Verantwortlichkeiten

Das installierbare Paket liegt unter `src/mastercard_helper`. Die Module außerhalb von `ui` importieren kein Streamlit. Ein Paketimport startet keinen Server, lädt kein KI-Modell und erzeugt keine Dateien. Erst das Anlegen eines `ReceiptService` initialisiert bei Bedarf dessen ausdrücklich angegebenes Datenverzeichnis.

| Modul | Verantwortung |
| --- | --- |
| `service` | Öffentliche Anwendungsschnittstelle, Zusammenstellung der Anwendungsfälle |
| `domain` | Reine Python-Regeln: Filtern, Änderungsvergleich, Statuswechsel, Zahlen- und Datumsprüfung, Korrekturen |
| `storage` | Excel lesen/schreiben, Katalog, Personen, Sperre und atomare Dateierneuerung |
| `reports` | Gespeicherte offene Zuweisungen auswählen und Excel-Ausgabe erzeugen |
| `config` | Projektverzeichnis, lokale Importpfade und verständliche Konfigurationsfehler |
| `importer` | Serieller Importauftrag, Fortschritt, Duplikaterkennung und Worker-Prozess |
| `import_worker` | Kleine eigenständige Nantislib-Anbindung im GPU-Interpreter |
| `launcher`, `__main__` | Lokalen Streamlit-Server starten, Bereitschaft prüfen, Browser öffnen |
| `ui` | Darstellung, Dialoge, Widget-Zustand und Übersetzung der Benutzereingaben |

`start.py` im Projektstamm ist nur ein VSCode-Einstieg. Es startet das installierte Paket mit dem Python-Interpreter aus `.venv`. Alte Implementierungen im Projektstamm sind entfernt.

## Fachliche Funktionen und Oberfläche

Die Oberfläche verwendet `ReceiptService`. Sie enthält keine eigene Filterlogik, Betragskonvertierung, Exportauswahl oder Implementierung des Sammelabschlusses. Die Buchungsbearbeitung läuft über IDs und die gemeinsame Änderungsprüfung. Der Service liefert normale Python-Daten, Excel-Bytes oder Ausnahmen.

Ein Bestätigungsdialog ist Aufgabe der Oberfläche. Die Fachfunktion `complete_all` benötigt keinen Browserdialog: Sie liefert einen neuen Entwurf und speichert nicht. Ein Skript darf sie deshalb ebenfalls verwenden und selbst entscheiden, wann es speichert.

Streamlit hält Entwurf, gespeicherte Vergleichskopie, aktuelle Auswahl und Tabellenrevision in `session_state`. Der Wechsel zu einer anderen Abrechnung oder Ansicht wird bei offenen Änderungen abgefangen. `ui.person_tasks` hält vollständige Entwürfe je Arbeitsmappe und zeigt über die gemeinsame Fachfunktion `person_tasks` eine gefilterte Personenansicht aus allen Abrechnungen. Zusammengesetzte Anzeige-IDs werden vor Änderungen wieder auf Abrechnung und Buchung aufgeteilt. Die Speicherung betrifft nur geänderte Arbeitsmappen; schlägt eine spätere Speicherung fehl, bleiben bereits geschriebene Arbeitsmappen gespeichert und die übrigen Entwürfe erhalten. Ein Tab-Neuladen verliert dagegen ungespeicherte Sitzungsdaten. Diese Einschränkung bleibt ausdrücklich sichtbar und dokumentiert.

Die eigene Tabellenkomponente ist weiterhin erforderlich: Native Auswahlfelder ermöglichen die gewünschte Ein-Klick-Bedienung. Bestehende HTML-Steuerelemente bleiben bei normalen Änderungen erhalten. Nach Verwerfen, Laden oder Sammelabschluss wird die Tabellenrevision erneuert, damit alte Komponentenänderungen nicht erneut angewendet werden. Die Assets werden als Paketressourcen ausgeliefert.

Die EUR-Bestätigung verwendet eine gesonderte Anfrage mit eindeutiger ID. Der Service schreibt gezielt nur diesen Betrag und die Prüfkennzeichnung; der UI-Adapter gleicht diese Felder in Entwurf und Vergleichskopie ab. Erst die zugehörige Erfolgsantwort bewegt den Fokus zum nächsten angezeigten EUR-Feld. Fehler halten ihn im aktuellen Feld. Die Tabellenrevision wird durch eine EUR-Bestätigung nicht erneuert; normale Entwurfsänderungen werden dabei nicht pauschal gespeichert.

## Datenfluss

```mermaid
flowchart TD
  Python[Python-Skript] --> Service[ReceiptService]
  UI[Streamlit-Oberfläche] --> Service
  Service --> Domain[domain: Regeln und Entwürfe]
  Service --> Storage[storage: Excel-Dateien]
  Service --> Reports[reports: Personenexport]
  Service --> Importer[ImportJob]
  Importer --> Worker[Nantislib-Worker im GPU-Interpreter]
  Worker --> Workbook[Erkannte Excel-Arbeitsmappe]
  Workbook --> Storage
```

Der Import verarbeitet pro Auftrag eine PDF nach der anderen. Er arbeitet mit einer temporären Kopie der Eingabe, damit Hash und erkannte Daten zur gleichen Dateiversion gehören. Ein bereits bekannter SHA256 wird übersprungen. Nur vollständig erkannte Seiten und Arbeitsmappen mit Buchungen werden registriert. Prüfprobleme bleiben erhalten und müssen kontrolliert werden.

Die Quellverzeichnisse werden dem Import ausdrücklich als `input_dirs` übergeben. Die Oberfläche verwendet dafür die rekursiv zu verarbeitenden Mastercard- und Kontoauszugspfade aus `[paths]`; die DATEV-Quelle ist noch keinem Reader zugeordnet. Persistenzverzeichnis und Quellordner sind unabhängig voneinander.

## Zwei Python-Umgebungen

Poetry verwaltet die Anwendung, openpyxl, Streamlit und Testwerkzeuge. Der vorhandene Nantislib-Interpreter verwaltet die GPU-Abhängigkeiten. Der Importer übergibt Modellpfade und Dateipfade ausdrücklich an den Worker und setzt den Nantislib-Quellpfad nur in dessen Prozessumgebung. Die GUI muss im GPU-Interpreter nicht installiert werden. Die Nantislib-Installation wird durch dieses Projekt nicht geändert.

Die Konfiguration wird im aufrufenden Prozess geladen und als `ImportSettings` weitergereicht. Der Worker liest keine zweite Konfiguration. Er ist absichtlich als eigenständig ausführbare Paketdatei implementiert, weil der andere Interpreter das Anwendungspaket nicht kennen muss.

## Spätere KPIs

Künftige Auswertungen lesen über `ReceiptService.read_statement` die gespeicherten Buchungen mit wirksamen Korrekturen. Sie gehören in ein eigenes Fachmodul, nicht in Streamlit und nicht in den Excel-Adapter. Die Oberfläche zeigt anschließend nur die Ergebnisse dieser Funktionen an.

Noch nicht festgelegt sind Kennzahlen, Kategorien, Zeitachsen, Währungsumrechnung und die Abgrenzung von Kartenabbuchungen auf Bankkonten. Insbesondere dürfen Kartenumsätze und deren Sammelabbuchung nicht ungeprüft zusammengezählt werden. Deshalb führt dieser Umbau weder ein vereinheitlichtes Finanzschema noch KPI-Berechnungen ein. Zahlen werden auch nicht allein für spätere KPIs stillschweigend neu interpretiert.
