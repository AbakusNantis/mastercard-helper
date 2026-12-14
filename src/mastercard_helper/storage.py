"""Excel storage. Source sheets are never changed by tracking edits."""
from contextlib import contextmanager
from pathlib import Path
import hashlib
import os
import tempfile
import uuid

from openpyxl import Workbook, load_workbook
from .domain import TRACKING_FIELDS

TRACKING = 'Bearbeitung'
HEADERS = list(TRACKING_FIELDS)


def text_cell(cell, value):
    cell.value = value
    if isinstance(value, str):
        cell.data_type = 's'


def append(ws, values):
    row = ws.max_row + 1 if ws.cell(1, 1).value is not None else 1
    for col, value in enumerate(values, 1):
        text_cell(ws.cell(row, col), value)


def atomic_save(wb, target):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(suffix='.xlsx', dir=target.parent)
    os.close(fd)
    try:
        wb.save(name)
        os.replace(name, target)
    finally:
        Path(name).unlink(missing_ok=True)


def records(ws):
    rows = list(ws.values)
    return [dict(zip(rows[0], values)) for values in rows[1:]] if rows else []


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.inbox = self.root / 'eingang'
        self.statements = self.root / 'abrechnungen'
        self.catalog = self.root / 'verwaltung.xlsx'
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.statements.mkdir(parents=True, exist_ok=True)
        if not self.catalog.exists():
            wb = Workbook()
            wb.active.title = 'Listen'
            append(wb.active, ['ID', 'Name', 'SHA256', 'Quelldatei'])
            ws = wb.create_sheet('Personen')
            for value in ['Name', 'Sebastian', 'Henrik', 'Basti']:
                append(ws, [value])
            atomic_save(wb, self.catalog)
            wb.close()

    @contextmanager
    def locked(self):
        lock = self.root / '.schreibsperre'
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise ValueError('Eine andere Aktion schreibt gerade Daten. Bitte erneut versuchen. Nach einem Absturz gegebenenfalls data/.schreibsperre entfernen.')
        try:
            os.close(fd)
            yield
        finally:
            lock.unlink(missing_ok=True)

    def lists(self):
        wb = load_workbook(self.catalog)
        try:
            return records(wb['Listen'])
        finally:
            wb.close()

    def people(self):
        wb = load_workbook(self.catalog)
        try:
            return [r['Name'] for r in records(wb['Personen'])]
        finally:
            wb.close()

    def add_person(self, name):
        name = name.strip()
        if not name:
            raise ValueError('Bitte einen Namen eingeben.')
        with self.locked():
            wb = load_workbook(self.catalog)
            try:
                if name.casefold() in [r['Name'].casefold() for r in records(wb['Personen'])]:
                    raise ValueError('Diese Person existiert bereits.')
                append(wb['Personen'], [name])
                atomic_save(wb, self.catalog)
            finally:
                wb.close()

    def rename(self, ident, name):
        if not name.strip():
            raise ValueError('Bitte einen Listennamen eingeben.')
        with self.locked():
            wb = load_workbook(self.catalog)
            try:
                for row in wb['Listen'].iter_rows(min_row=2):
                    if row[0].value == ident:
                        text_cell(row[1], name.strip())
                        break
                else:
                    raise ValueError('Abrechnung nicht gefunden.')
                atomic_save(wb, self.catalog)
            finally:
                wb.close()

    @staticmethod
    def digest(pdf):
        return hashlib.sha256(Path(pdf).read_bytes()).hexdigest()

    def register(self, pdf, generated, digest):
        with self.locked():
            if digest in {r['SHA256'] for r in self.lists()}:
                return False
            ident = uuid.uuid4().hex
            wb = load_workbook(generated)
            try:
                if 'Buchungen' not in wb.sheetnames or wb['Buchungen'].max_row < 2:
                    raise ValueError('Keine Buchungen erkannt; die PDF wurde nicht aufgenommen.')
                ws = wb.create_sheet(TRACKING)
                append(ws, HEADERS)
                for _ in range(2, wb['Buchungen'].max_row + 1):
                    append(ws, [uuid.uuid4().hex, 'offen', '', '', '{}', False])
                atomic_save(wb, self.statements / f'{ident}.xlsx')
            finally:
                wb.close()
            # The catalog is the commit point; an interrupted import can leave only an unlisted workbook.
            catalog = load_workbook(self.catalog)
            try:
                append(catalog['Listen'], [ident, Path(pdf).stem, digest, Path(pdf).name])
                atomic_save(catalog, self.catalog)
            finally:
                catalog.close()
            return True

    def path(self, ident):
        if ident not in {r['ID'] for r in self.lists()}:
            raise ValueError('Unbekannte Abrechnung.')
        return self.statements / f'{ident}.xlsx'

    def read_parts(self, ident):
        wb = load_workbook(self.path(ident))
        try:
            return (records(wb['Buchungen']), records(wb[TRACKING]),
                    records(wb['Prüfung']) if 'Prüfung' in wb.sheetnames else [])
        finally:
            wb.close()

    def save_tracking(self, ident, rows):
        # Caller holds locked() while reading, validating and writing.
        path = self.path(ident)
        wb = load_workbook(path)
        try:
            ws = wb[TRACKING]
            for column, header in enumerate(HEADERS, 1):
                text_cell(ws.cell(1, column), header)
            ws.delete_rows(2, ws.max_row)
            for values in rows:
                append(ws, values)
            atomic_save(wb, path)
        finally:
            wb.close()
