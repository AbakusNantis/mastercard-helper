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
        return self.store.people()

    def add_person(self, name: str) -> None:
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
        tracking_fields = ('ID', 'Status', 'Person', 'Notiz')
        source = [{k: v for k, v in row.items() if k not in tracking_fields} for row in rows]
        prepared = domain.prepare_tracking(source, rows, edited, self.list_people())
        normalized = [dict(zip((*tracking_fields, 'Korrekturen'), row)) for row in prepared]
        return domain.merge_bookings(source, normalized)

    filter_bookings = staticmethod(domain.filter_bookings)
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

    def import_pdfs(self, settings, *, background=False):
        """Return an ImportJob; synchronous by default for use in scripts."""
        from .importer import ImportJob
        job = ImportJob()
        if background:
            job.start(self, settings)
        else:
            job.run(self, settings)
        return job
