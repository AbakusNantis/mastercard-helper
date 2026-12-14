"""Public application API. Explicit persistence, independent of Streamlit."""
from pathlib import Path

from . import domain
from .storage import Store


class ReceiptService:
    def __init__(self, data_dir: str | Path):
        self.store = Store(data_dir)

    @property
    def data_dir(self) -> Path:
        return self.store.root

    @property
    def inbox(self) -> Path:
        return self.store.inbox

    def list_statements(self) -> list[dict]:
        return sorted(self.store.lists(), key=lambda entry: (entry['Name'].casefold(), entry['ID']))

    def rename_statement(self, ident: str, name: str) -> None:
        self.store.rename(ident, name)

    def list_people(self) -> list[str]:
        people = self.store.people()
        if domain.OWN_RECEIPT_PERSON not in people:
            people.append(domain.OWN_RECEIPT_PERSON)
        return people

    def add_person(self, name: str) -> None:
        if name.strip().casefold() == domain.OWN_RECEIPT_PERSON.casefold():
            raise ValueError('Diese Person existiert bereits.')
        self.store.add_person(name)

    def read_statement(self, ident: str) -> tuple[list[dict], list[dict]]:
        source, tracking, issues = self.store.read_parts(ident)
        return domain.merge_bookings(source, tracking), issues

    def save_statement(self, ident: str, rows: list[dict]) -> None:
        """Validate the entire draft, then atomically replace tracking data."""
        with self.store.locked():
            source, tracking, _ = self.store.read_parts(ident)
            prepared = domain.prepare_tracking(source, tracking, rows, self.list_people())
            self.store.save_tracking(ident, prepared)

    def apply_changes(self, rows: list[dict], changes: dict | None) -> list[dict]:
        edited = domain.apply_changes(rows, changes)
        # Validate against the draft's known types without writing or mutating it.
        tracking_fields = ('ID', 'Status', 'Person', 'Notiz', domain.EUR_CHECKED)
        source = [{k: v for k, v in row.items() if k not in tracking_fields} for row in rows]
        prepared = domain.prepare_tracking(source, rows, edited, self.list_people())
        normalized = [dict(zip(domain.TRACKING_FIELDS, row)) for row in prepared]
        return domain.merge_bookings(source, normalized)

    def confirm_eur_amount(self, statement_id: str, booking_id: str, value) -> float:
        """Persist only this booking's EUR value and review flag, under one write lock."""
        amount = domain.numeric_correction(value, domain.EUR)
        with self.store.locked():
            source, tracking, _ = self.store.read_parts(statement_id)
            rows = domain.merge_bookings(source, tracking)
            row = next((row for row in rows if row['ID'] == booking_id), None)
            if row is None:
                raise ValueError('Unbekannte Buchungs-ID.')
            if domain.EUR not in row:
                raise ValueError('Diese Abrechnung hat keine Spalte „Betrag in EUR“.')
            row[domain.EUR] = amount
            prepared = domain.prepare_tracking(source, tracking, rows, self.list_people(), confirmed_ids={booking_id})
            self.store.save_tracking(statement_id, prepared)
        return amount

    @staticmethod
    def reconcile_eur_confirmation(rows, booking_id, amount):
        """Align one draft/baseline field after a targeted write; preserve other edits."""
        from copy import deepcopy
        result = deepcopy(rows)
        for row in result:
            if row['ID'] == booking_id:
                row[domain.EUR] = amount
                row[domain.EUR_CHECKED] = True
                break
        return result

    filter_bookings = staticmethod(domain.filter_bookings)
    person_tasks = staticmethod(domain.person_tasks)
    complete_all = staticmethod(domain.complete_all)
    has_changes = staticmethod(domain.has_changes)
    open_count = staticmethod(domain.open_count)

    def register_import(self, pdf, generated, digest=None):
        pdf = Path(pdf)
        return self.store.register(pdf, generated, digest or self.store.digest(pdf))

    def known_digests(self):
        return {entry['SHA256'] for entry in self.store.lists()}

    def workbook_bytes(self, ident: str) -> bytes:
        return self.store.path(ident).read_bytes()

    def export_missing_receipts(self, person: str, selected: list[str]) -> tuple[bytes, int]:
        from .reports import export_missing_receipts
        return export_missing_receipts(self, person, selected)

    def import_pdfs(self, settings, *, input_dirs=None, background=False):
        """Return an ImportJob; synchronous by default for use in scripts."""
        from .importer import ImportJob
        job = ImportJob()
        if background:
            job.start(self, settings, input_dirs=input_dirs)
        else:
            job.run(self, settings, input_dirs=input_dirs)
        return job
