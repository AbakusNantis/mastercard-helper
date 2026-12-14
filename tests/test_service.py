from copy import deepcopy
from pathlib import Path
import subprocess
import sys

import pytest

from conftest import seed_statement
from mastercard_helper.config import load_settings


def test_complete_workflow_without_ui(service, tmp_path):
    ident = seed_statement(service, tmp_path, rows=[['Datum', 'Betrag', 'Text'],
                           ['2026-11-20', -12.5, 'Shop'], ['2026-11-21', -20, 'Bank']])
    rows, _ = service.read_statement(ident)
    saved = deepcopy(rows)
    edited = service.apply_changes(rows, {rows[0]['ID']: {'Status': 'angefragt', 'Person': 'Henrik', 'Betrag': '-13,25'}})
    assert rows == saved
    assert edited[0]['Betrag'] == -13.25
    assert service.has_changes(edited, saved)
    assert len(service.filter_bookings(edited, status='angefragt', person='Henrik', search='shop')) == 1
    assert len(service.filter_bookings(edited, person='')) == 1
    assert service.export_missing_receipts('Henrik', [ident])[1] == 0
    service.save_statement(ident, edited)
    assert service.export_missing_receipts('Henrik', [ident])[1] == 1
    done = service.complete_all(edited)
    assert service.open_count(done) == 0
    assert service.open_count(edited) == 2
    assert done[0]['Person'] == 'Henrik'
    service.save_statement(ident, done)
    assert service.export_missing_receipts('Henrik', [ident])[1] == 0


def test_apply_rejects_bad_values_without_mutation(service, tmp_path):
    ident = seed_statement(service, tmp_path)
    rows, _ = service.read_statement(ident)
    for fields in [{'Status': 'invalid'}, {'Person': 'Unknown'}, {'Betrag': 'abc'}, {'Datum': '2026-02-30'}]:
        before = deepcopy(rows)
        with pytest.raises(ValueError):
            service.apply_changes(rows, {rows[0]['ID']: fields})
        assert rows == before
    with pytest.raises(ValueError, match='ID'):
        service.apply_changes(rows, {'unknown': {'Status': 'erledigt'}})


def test_core_import_needs_no_streamlit_and_creates_no_files(tmp_path):
    script = '''
import builtins, pathlib, sys
original = builtins.__import__
def guarded(name, *args, **kwargs):
    if name.startswith(('streamlit', 'torch', 'nantislib')):
        raise AssertionError('Core attempted to import ' + name)
    return original(name, *args, **kwargs)
builtins.__import__ = guarded
before = set(pathlib.Path.cwd().iterdir())
import mastercard_helper
from mastercard_helper import domain, reports, config, importer
assert set(pathlib.Path.cwd().iterdir()) == before
assert 'streamlit' not in sys.modules
'''
    subprocess.run([sys.executable, '-c', script], cwd=tmp_path, check=True)


def test_configuration_missing_or_bad_does_not_block_tracking(tmp_path):
    settings = load_settings(tmp_path)
    assert settings.pdf_import is None
    assert settings.data_dir == tmp_path / 'data'
    (tmp_path / 'config.toml').write_text('invalid [toml', encoding='utf-8')
    assert load_settings(tmp_path).pdf_import is None


def test_configuration_resolves_relative_paths_once(tmp_path, import_settings):
    (tmp_path / 'config.toml').write_text(
        "[import]\npython = '" + str(import_settings.python) + "'\nlibrary = '.'\nmodel = '.'\nocr = 'ocr.onnx'\n", encoding='utf-8')
    settings = load_settings(tmp_path)
    assert settings.pdf_import.library == tmp_path
    assert settings.pdf_import.ocr == tmp_path / 'ocr.onnx'


def test_assets_and_worker_are_packaged():
    from importlib.resources import files
    package = files('mastercard_helper')
    assert package.joinpath('import_worker.py').is_file()
    for name in ('table.js', 'table.css'):
        assert package.joinpath('ui', 'assets', name).read_text(encoding='utf-8')


def test_existing_people_are_not_overwritten(service):
    from openpyxl import load_workbook
    wb = load_workbook(service.store.catalog)
    wb['Personen'].delete_rows(4)
    wb.save(service.store.catalog)
    wb.close()
    from mastercard_helper import ReceiptService
    reopened = ReceiptService(service.data_dir)
    assert reopened.store.people() == ['Sebastian', 'Henrik']
    assert reopened.list_people() == ['Sebastian', 'Henrik', 'Bastian']


def test_own_receipt_assigns_bastian_and_persists(service, tmp_path):
    ident = seed_statement(service, tmp_path)
    rows, _ = service.read_statement(ident)
    edited = service.apply_changes(rows, {rows[0]['ID']: {'Status': 'Eigenbeleg', 'Person': 'Henrik'}})
    assert rows[0]['Person'] == ''
    assert edited[0]['Person'] == 'Bastian'
    assert service.open_count(edited) == 1
    reassigned = service.apply_changes(edited, {rows[0]['ID']: {'Person': 'Sebastian'}})
    assert reassigned[0]['Person'] == 'Bastian'
    # Direct API callers get the same automatic assignment without apply_changes.
    rows[0].update(Status='Eigenbeleg', Person='')
    service.save_statement(ident, rows)
    saved, _ = service.read_statement(ident)
    assert saved[0]['Status'] == 'Eigenbeleg' and saved[0]['Person'] == 'Bastian'
    assert service.export_missing_receipts('Bastian', [ident])[1] == 0
    completed = service.complete_all(saved)
    assert completed[0]['Person'] == 'Bastian'
    service.save_statement(ident, completed)
