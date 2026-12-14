from copy import deepcopy
from io import BytesIO

from openpyxl import load_workbook
import pytest

from conftest import seed_statement
from mastercard_helper import ReceiptService, storage
from mastercard_helper.domain import EUR, EUR_CHECKED


@pytest.fixture
def eur_statement(service, tmp_path):
    ident = seed_statement(service, tmp_path, rows=[['Datum', EUR, 'Buchungstext'],
        ['2026-11-20', -10.5, 'Shop'], ['2026-11-21', '127,50 +', 'Erstattung']])
    return service, ident


def test_targeted_confirmation_keeps_other_edits_unsaved(eur_statement):
    service, ident = eur_statement
    rows, _ = service.read_statement(ident)
    baseline = deepcopy(rows)
    draft = service.apply_changes(rows, {rows[0]['ID']: {'Status': 'angefragt', 'Person': 'Henrik', 'Notiz': 'Entwurf'},
                                        rows[1]['ID']: {EUR: '140,00'}})
    amount = service.confirm_eur_amount(ident, rows[0]['ID'], '-12,75')
    draft = service.reconcile_eur_confirmation(draft, rows[0]['ID'], amount)
    baseline = service.reconcile_eur_confirmation(baseline, rows[0]['ID'], amount)
    saved, _ = ReceiptService(service.data_dir).read_statement(ident)
    assert saved[0][EUR] == -12.75 and saved[0][EUR_CHECKED]
    assert saved[0]['Status'] == 'offen' and saved[0]['Person'] == '' and saved[0]['Notiz'] == ''
    assert saved[1][EUR] == '127,50 +'
    assert draft[0]['Status'] == 'angefragt' and draft[1][EUR] == 140
    assert service.has_changes(draft, baseline)
    service.save_statement(ident, draft)
    persisted, _ = service.read_statement(ident)
    assert persisted[0][EUR_CHECKED] and not persisted[1][EUR_CHECKED]
    assert persisted[0]['Notiz'] == 'Entwurf'


def test_unchanged_confirmation_and_later_edit(eur_statement):
    service, ident = eur_statement
    rows, _ = service.read_statement(ident)
    service.confirm_eur_amount(ident, rows[0]['ID'], '-10,50')
    rows, _ = service.read_statement(ident)
    assert rows[0][EUR_CHECKED]
    equivalent = service.apply_changes(rows, {rows[0]['ID']: {EUR: '-10,50'}})
    assert equivalent[0][EUR_CHECKED]
    changed = service.apply_changes(rows, {rows[0]['ID']: {EUR: '-11,00'}})
    assert not changed[0][EUR_CHECKED]
    service.save_statement(ident, changed)
    assert not service.read_statement(ident)[0][0][EUR_CHECKED]


@pytest.mark.parametrize('bad', ['', None, 'abc', 'NaN', 'inf', True])
def test_invalid_amount_does_not_change_file(eur_statement, bad):
    service, ident = eur_statement
    rows, _ = service.read_statement(ident)
    before = service.workbook_bytes(ident)
    with pytest.raises(ValueError):
        service.confirm_eur_amount(ident, rows[0]['ID'], bad)
    assert service.workbook_bytes(ident) == before


def test_atomic_failure_and_legacy_workbook(eur_statement, monkeypatch):
    service, ident = eur_statement
    path = service.store.path(ident)
    wb = load_workbook(path)
    wb['Bearbeitung'].delete_cols(6)
    original = list(wb['Buchungen'].values)
    wb.save(path)
    wb.close()
    rows, _ = service.read_statement(ident)
    assert not rows[0][EUR_CHECKED]
    before = path.read_bytes()
    replace = storage.os.replace
    def blocked(*args):
        raise PermissionError('Excel gesperrt')
    monkeypatch.setattr(storage.os, 'replace', blocked)
    with pytest.raises(PermissionError):
        service.confirm_eur_amount(ident, rows[1]['ID'], '128,75 +')
    assert path.read_bytes() == before
    monkeypatch.setattr(storage.os, 'replace', replace)
    service.confirm_eur_amount(ident, rows[1]['ID'], '128,75 +')
    wb = load_workbook(path)
    assert wb['Bearbeitung'].cell(1, 6).value == EUR_CHECKED
    assert list(wb['Buchungen'].values) == original
    wb.close()
    rows, _ = service.read_statement(ident)
    rows[1]['Person'] = 'Henrik'
    service.save_statement(ident, rows)
    exported, count = service.export_missing_receipts('Henrik', [ident])
    wb = load_workbook(BytesIO(exported))
    headers = [c.value for c in wb.active[1]]
    assert EUR_CHECKED not in headers
    assert wb.active.cell(2, headers.index(EUR) + 1).value == 128.75
    assert count == 1
    wb.close()


def test_requires_exact_eur_column(service, tmp_path):
    ident = seed_statement(service, tmp_path)
    rows, _ = service.read_statement(ident)
    with pytest.raises(ValueError, match='keine Spalte'):
        service.confirm_eur_amount(ident, rows[0]['ID'], 10)
