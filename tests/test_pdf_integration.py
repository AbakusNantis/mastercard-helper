"""Optional real PDF test; input is explicitly supplied and never tracked in Git."""
import hashlib
from pathlib import Path

import pytest

from mastercard_helper import ReceiptService
from mastercard_helper.config import load_settings


@pytest.mark.pdf
def test_real_pdf_to_tracking(tmp_path, request):
    directory = request.config.getoption('--pdf-dir')
    if not directory:
        pytest.skip('Bitte --pdf-dir mit einem lokalen Ordner privater Test-PDFs angeben.')
    pdfs = [p for p in sorted(Path(directory).resolve().glob('*'))
            if p.is_file() and p.suffix.lower() == '.pdf']
    if not pdfs:
        pytest.skip('Keine PDFs im angegebenen Testordner gefunden.')
    settings = load_settings()
    if settings.pdf_import is None:
        pytest.skip(settings.import_error)
    service = ReceiptService(tmp_path / 'data')
    for pdf in pdfs:
        (service.inbox / pdf.name).write_bytes(pdf.read_bytes())
    job = service.import_pdfs(settings.pdf_import)
    running, log = job.snapshot()
    assert not running
    assert 'FEHLER' not in log, log
    assert len(service.list_statements()) == len({hashlib.sha256(p.read_bytes()).hexdigest() for p in pdfs})
    for entry in service.list_statements():
        rows, _ = service.read_statement(entry['ID'])
        assert rows
        assert all(row['Status'] == 'offen' for row in rows)
