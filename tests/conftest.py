from pathlib import Path

from openpyxl import Workbook
import pytest

from mastercard_helper import ReceiptService
from mastercard_helper.storage import append


def pytest_addoption(parser):
    parser.addoption('--pdf-dir', help='Local private PDF input directory for optional PDF integration tests')


def seed_statement(service, directory, name='fixture', rows=None):
    """Synthetic workbook with the original Nantislib sheet structure."""
    directory = Path(directory)
    source = directory / f'{name}.xlsx'
    pdf = directory / f'{name}.pdf'
    pdf.write_bytes(name.encode())
    wb = Workbook()
    wb.active.title = 'Buchungen'
    for row in rows or [['Datum', 'Buchungstext', 'Betrag'], ['2026-11-20', 'Shop', -10]]:
        append(wb.active, row)
    for sheet in ('Originalwerte', 'Prüfung', 'Abrechnung', 'Anlagen'):
        append(wb.create_sheet(sheet), ['Hinweis'])
    wb.save(source)
    wb.close()
    service.register_import(pdf, source)
    return next(e['ID'] for e in service.list_statements() if e['Quelldatei'] == pdf.name)


@pytest.fixture
def service(tmp_path):
    return ReceiptService(tmp_path / 'data')


@pytest.fixture
def import_settings(tmp_path):
    from mastercard_helper.config import ImportSettings
    import sys
    ocr = tmp_path / 'ocr.onnx'
    ocr.write_bytes(b'fake model for mocked worker')
    return ImportSettings(Path(sys.executable), tmp_path, tmp_path, ocr)
