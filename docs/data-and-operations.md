# Daten und Betrieb

## Welche Dateien gehören wozu?

| Ort | Inhalt | Umgang |
| --- | --- | --- |
| `data/verwaltung.xlsx` | Abrechnungsverzeichnis und Personen | Produktive Daten, sichern |
| `data/abrechnungen/<ID>.xlsx` | Originalerkennung und Bearbeitung | Produktive Daten, sichern |
| `data/eingang` | Eingelegte PDF-Originale | Produktive Eingaben, sichern |
| `[paths].mastercard`, `[paths].kontoauszuege` | Konfigurierte PDF-Quellordner samt Unterordnern | Produktive Originale, ebenfalls sichern |
| `[paths].datev_export` | Aus DATEV exportierte Eingabedateien | Noch keine Verarbeitung; ebenfalls sichern |
| `config.toml` | Persönliche Interpreter- und Modellpfade | Lokal, nicht versioniert |
| `.cache` | Werkzeuge und erzeugte Testläufe | Meist neu erzeugbar; Werkzeugabhängigkeiten beachten |
| Temporäre pytest-Verzeichnisse | Synthetische Arbeitsmappen oder ausdrücklich gewählte PDF-Testkopien | Keine produktiven Daten |

Es gibt keinen automatisch befüllten Beispiel-Datenordner. Beim Umbau am 11.12.2026 war `data` nicht vorhanden und `prototype-data` leer. Es wurden weder produktive Daten angelegt noch frühere Testausgaben als Arbeitsbestand wiederhergestellt.

## Excel-Format

`verwaltung.xlsx` enthält `Listen` mit `ID`, `Name`, `SHA256`, `Quelldatei` und `Personen` mit `Name`. Die UUID einer Abrechnung ist unabhängig von ihrem Anzeigenamen. Umbenennen verändert keine Arbeitsmappen-ID.

Die Arbeitsmappe pro Abrechnung behält die von Nantislib gelieferten Blätter `Buchungen`, `Abrechnung`, `Anlagen`, `Prüfung` und `Originalwerte`. Die App ergänzt `Bearbeitung` mit `ID`, `Status`, `Person`, `Notiz`, `Korrekturen` und `Betrag in EUR geprüft`.

`Korrekturen` enthält ein JSON-Objekt mit ausschließlich abweichenden Buchungsfeldern. Originalwerte werden nicht überschrieben. Buchungs-ID und Zuordnung zur ursprünglichen Zeile bleiben bestehen. Die Lesefunktion legt Korrekturen über die Originalwerte und stellt Datumswerte als ISO-Zeichenketten bereit. Unklare Originalbeträge können weiterhin Text sein; unveränderte Originaltexte werden beim Speichern nicht zwangsweise als Zahlen geprüft.

Der Strukturumbau ändert diese Formate nicht. Er erfordert keine Neuerkennung der PDFs und keine Excel-Migration. Vorhandene Personenlisten werden nicht um vorbelegte Namen ergänzt.

Die spätere EUR-Prüfung ergänzt ausschließlich die boolesche Prüfspalte. Alte Arbeitsmappen ohne diese Spalte werden als ungeprüft gelesen; beim nächsten Schreiben wird die Spalte automatisch ergänzt. Bestehende Korrekturen und Buchungs-IDs bleiben erhalten.

Return im EUR-Feld validiert und speichert nur den Betrag und die Prüfbestätigung dieser Buchung. Die übrigen gespeicherten Werte werden unter derselben Schreibsperre gelesen und beibehalten. Status, Person, Notizen und andere ungespeicherte Eingaben bleiben im Entwurf. Die Bestätigung gilt unabhängig vom Belegstatus: Ein geprüfter Betrag bedeutet nicht, dass der Beleg erledigt ist. Eine normale Betragsänderung hebt die Bestätigung auf; erneutes Return bestätigt den neuen Betrag. Die interne Prüfspalte wird nicht zusätzlich im Personenexport ausgegeben.

## Lokale Konfiguration

`config.example.toml` nach `config.toml` kopieren; bestehende lokale Einstellungen nicht überschreiben. Unter `[paths]` die drei Datenquellen konfigurieren, beispielsweise:

```toml
[paths]
mastercard = 'D:\Buchhaltung\Mastercard'
kontoauszuege = 'D:\Buchhaltung\Kontoauszüge'
datev_export = 'D:\Buchhaltung\DATEV'
```

Alle drei Einträge sind erforderlich, wenn `[paths]` vorhanden ist; leere oder ungültige Einträge blockieren den Import statt auf andere Ordner auszuweichen. Fehlt der Abschnitt vollständig, bleibt `data/eingang` aktiv. Relative Pfade beziehen sich auf das Projektverzeichnis. Die Ordner werden nicht automatisch angelegt und ihre Dateien nicht verschoben. Nicht lesbare oder fehlende PDF-Quellen erscheinen im Importprotokoll; vorhandene andere Quellen werden trotzdem verarbeitet. Der DATEV-Pfad wird nur bereitgestellt, nicht vom PDF-Importer durchsucht.

Die Datenquellen werden unabhängig von `[import]` eingelesen und angezeigt. Unter `[import]` müssen für eine tatsächliche PDF-Verarbeitung alle vier Umgebungs-/Modellpfade vorhanden sein:

- `python`: Interpreter der eingerichteten Nantislib-GPU-Umgebung.
- `library`: Nantislib-Quellverzeichnis `src`.
- `model`: Vollständiger lokaler Qwen-Modellordner.
- `ocr`: Vorhandene Latin-OCR-Modelldatei.

Relative Pfade werden gegen das Projektverzeichnis aufgelöst. Die Oberfläche benötigt keine dieser Angaben für Bearbeitung oder Exporte. Ungültige oder fehlende Angaben werden beim Importbereich angezeigt; sie verhindern den Start der restlichen Anwendung nicht. Das Vorhandensein der Dateien ist keine vollständige Prüfung der CUDA- und Modellkompatibilität.

Der Play-Starter setzt das Arbeitsverzeichnis auf das Projektverzeichnis. Beim Paketstart aus einem Terminal ist dessen Arbeitsverzeichnis der Standard. Intern übergibt der Launcher `MASTERCARD_HELPER_PROJECT_DIR` an den Server, damit App und Launcher dieselben Dateien verwenden. Für Skripte sind ein explizites Datenverzeichnis und `load_settings(project_dir)` vorzuziehen.

## Sicherung und Wiederherstellung

Die Anwendung beenden, dann den gesamten Ordner `data`, die konfigurierten externen Originalordner und die lokale `config.toml` sichern. Die Excel-Dateien nicht während des Schreibens kopieren. Für die Wiederherstellung diese Dateien zurückkopieren und die konfigurierten Pfade auf dem Zielrechner prüfen. `.venv` und Caches sind kein Ersatz für die Daten und müssen nicht Bestandteil einer Datensicherung sein.

Im Browser ungespeicherte Änderungen sind nicht in der Sicherung enthalten. Sie gehen bei Tab-Neuladen, Verbindungsverlust oder Beenden verloren. Vorher **Änderungen speichern** verwenden.

Ausnahme: Mit Return bestätigte EUR-Beträge sind bereits gespeichert. Sie überstehen Tab-Neuladen und das Verwerfen anderer Entwurfsänderungen.

## Speicherfehler und Sperren

Jede Arbeitsmappe wird vollständig in eine temporäre Datei im Zielverzeichnis geschrieben und anschließend mit `os.replace` ersetzt. Scheitert das Ersetzen, bleibt die bisherige Arbeitsmappe erhalten. Die Oberfläche behält den Entwurf und zeigt den Fehler an.

Bei gesperrten Dateien zuerst Excel schließen und erneut speichern. `data/.schreibsperre` verhindert gleichzeitig schreibende App-Aktionen. Bleibt diese Datei nach einem Absturz liegen, alle App- und Importprozesse beenden und erst dann ausschließlich diese Sperrdatei entfernen.

Die Registrierung schreibt zunächst die Abrechnungsarbeitsmappe und anschließend den Katalog. Ein Absturz dazwischen kann eine nicht im Katalog gelistete Arbeitsmappe hinterlassen. Solche Dateien nicht blind als neue Abrechnungen eintragen oder löschen; anhand einer Sicherung und der Original-PDF prüfen. Der Umbau führt keine automatische Reparatur oder Bereinigung produktiver Dateien ein.

## Importgrenzen

Identische PDFs werden anhand ihres Inhalts erkannt. Unterschiedliche PDFs mit gleichem Dateinamen bleiben unterschiedliche Abrechnungen. Eine überarbeitete PDF ersetzt keine bestehende Liste automatisch. Die Quelldatei im Eingangsordner bleibt liegen.

Die Suche ist rekursiv und berücksichtigt `.pdf` und `.PDF`. Überlappende Quellordner erzeugen keine mehrfachen Dateieinträge. Verzeichnis-Symlinks und Windows-Junctions innerhalb der Quellbäume werden nicht verfolgt.

Die GPU-Verarbeitung verwendet lokale Modelle ohne Cloud-Fallback. Fehler werden pro Datei protokolliert. Prüfhinweise aus Nantislib bleiben sichtbar, auch wenn ein Import technisch erfolgreich war. Insbesondere Summenabweichungen müssen anhand der PDF geprüft werden.
