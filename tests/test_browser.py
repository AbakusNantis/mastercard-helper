"""Opt-in browser regression: poetry run pytest -m browser."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

from mastercard_helper.domain import apply_changes
from conftest import seed_statement
from mastercard_helper import ReceiptService
from mastercard_helper.domain import EUR, EUR_CHECKED


def test_changes_follow_booking_ids_and_protect_source():
    rows = [{'ID': 'a', 'Status': 'offen', 'Person': '', 'Quelle: Seite': 1},
            {'ID': 'b', 'Status': 'offen', 'Person': '', 'Quelle: Seite': 2}]
    rows = apply_changes(rows, {'b': {'Status': 'angefragt', 'Person': 'Henrik', 'Quelle: Seite': 99},
                         'a': {'Person': 'Sebastian'}, })
    assert rows[0]['Person'] == 'Sebastian'
    assert rows[1]['Status'] == 'angefragt'
    assert rows[1]['Person'] == 'Henrik'
    assert rows[1]['Quelle: Seite'] == 2


@pytest.mark.browser
def test_single_click_dropdown_keeps_dom_and_scroll(tmp_path, browser_session):
    from playwright.sync_api import expect

    root = Path(__file__).parents[1]
    store = ReceiptService(tmp_path / 'data')
    data = [['Datum', 'Buchungstext', 'Betrag']] + [
        ['2026-11-20', f'Buchung {i}', '127,50 +' if i == 7 else -10.5] for i in range(40)]
    ident = seed_statement(store, tmp_path, rows=data)
    rows, _ = store.read_statement(ident)
    page, url = browser_session
    page.goto(url)
    table = page.get_by_role('table', name='Buchungen')
    table.wait_for()
    container = page.locator('.booking-scroll')
    # Components use a shadow root, which Playwright's locators traverse.
    assert table.locator('tbody tr').count() == 40
    assert container.evaluate('el => el.clientHeight >= el.scrollHeight - 1')
    expect(page.get_by_test_id('stApp')).to_have_css('background-color', 'rgb(255, 255, 255)')
    status = page.get_by_label(f"Status · {rows[7]['ID']}", exact=True)
    amount = page.get_by_label(f"Betrag · {rows[7]['ID']}", exact=True)
    assert amount.input_value() == '127,50 +'
    status.scroll_into_view_if_needed()
    position = 'el => [document.querySelector(\'[data-testid="stMain"]\').scrollTop, el.scrollTop, el.scrollLeft]'
    before = container.evaluate(position)
    expect(status).to_have_css('background-color', 'rgb(254, 226, 226)')
    status.evaluate("el => el.dataset.regressionMarker = 'same-control'")
    status.click()
    page.keyboard.press('ArrowDown')
    page.keyboard.press('Enter')
    page.get_by_text('Ungespeicherte Änderungen', exact=True).wait_for()
    page.wait_for_timeout(500)
    assert status.input_value() == 'angefragt'
    assert status.get_attribute('data-regression-marker') == 'same-control'
    assert container.evaluate(position) == before
    expect(status).to_have_css('background-color', 'rgb(255, 237, 213)')
    person = page.get_by_label(f"Person · {rows[7]['ID']}", exact=True)
    person.click()
    page.keyboard.press('h')
    page.keyboard.press('Enter')
    page.wait_for_timeout(500)
    assert person.input_value() == 'Henrik'
    assert container.evaluate(position) == before
    expect(person).to_have_css('background-color', 'rgb(255, 237, 213)')
    status.select_option('offen')
    expect(status).to_have_css('background-color', 'rgb(255, 237, 213)')
    status.select_option('erledigt')
    expect(status).to_have_css('background-color', 'rgb(220, 252, 231)')
    status.select_option('angefragt')
    expect(status).to_have_css('background-color', 'rgb(255, 237, 213)')
    page.get_by_role('button', name='Änderungen speichern', exact=True).click()
    page.get_by_text('Alle Änderungen gespeichert', exact=True).wait_for()
    saved, _ = store.read_statement(ident)
    assert saved[7]['Status'] == 'angefragt'
    assert saved[7]['Person'] == 'Henrik'
    assert saved[7]['Betrag'] == '127,50 +'


@pytest.fixture
def browser_session(tmp_path, monkeypatch):
    from playwright.sync_api import sync_playwright
    root = Path(__file__).parents[1]
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    monkeypatch.setenv('TEMP', str(tmp_path))
    monkeypatch.setenv('TMP', str(tmp_path))
    env = dict(os.environ, STREAMLIT_BROWSER_GATHER_USAGE_STATS='false', MASTERCARD_HELPER_PROJECT_DIR=str(tmp_path))
    process = subprocess.Popen([sys.executable, '-m', 'streamlit', 'run', str(root / 'src/mastercard_helper/ui/app.py'),
                                '--server.address=127.0.0.1', f'--server.port={port}', '--server.headless=true'],
                               cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(url + '/_stcore/health', timeout=1).close()
                break
            except OSError:
                time.sleep(.1)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='msedge', headless=True)
            page = browser.new_page(viewport={'width': 1280, 'height': 720}, color_scheme='dark')
            yield page, url
            browser.close()
    finally:
        process.terminate()
        process.wait(timeout=10)


@pytest.mark.browser
def test_eur_enter_saves_only_amount_and_advances_focus(tmp_path, browser_session):
    from playwright.sync_api import expect
    service = ReceiptService(tmp_path / 'data')
    ident = seed_statement(service, tmp_path, rows=[['Datum', EUR, 'Buchungstext', 'Quelle: Text'],
        ['2026-11-20', 10, 'Shop', 'Original'], ['2026-11-21', 20, 'Bank', 'Original'],
        ['2026-11-22', 30, 'Restaurant', 'Original']])
    rows, _ = service.read_statement(ident)
    page, url = browser_session
    page.goto(url)
    table = page.get_by_role('table', name='Buchungen')
    table.wait_for()
    assert table.locator('th').all_text_contents()[:3] == ['Status', 'Person', EUR]
    amounts = [page.get_by_label(f'{EUR} · {row["ID"]}', exact=True) for row in rows]
    note = page.get_by_label(f'Notiz · {rows[0]["ID"]}', exact=True)
    note.fill('Nur im Entwurf')
    amounts[0].click()
    page.get_by_text('Ungespeicherte Änderungen', exact=True).wait_for()
    amounts[0].evaluate("el => el.dataset.identity = 'preserved'")
    amounts[0].fill('12,75')
    amounts[0].press('Enter')
    expect(amounts[1]).to_be_focused()
    assert amounts[0].get_attribute('data-identity') == 'preserved'
    saved, _ = service.read_statement(ident)
    assert saved[0][EUR] == 12.75 and saved[0][EUR_CHECKED]
    assert saved[0]['Notiz'] == ''
    expect(note).to_have_value('Nur im Entwurf')
    page.get_by_text('Ungespeicherte Änderungen', exact=True).wait_for()
    # Confirming an unchanged value must also be persisted.
    amounts[1].press('Enter')
    expect(amounts[2]).to_be_focused()
    assert service.read_statement(ident)[0][1][EUR_CHECKED]
    amounts[2].fill('invalid')
    amounts[2].press('Enter')
    expect(amounts[2]).to_have_attribute('aria-invalid', 'true')
    expect(amounts[2]).to_be_focused()
    assert service.read_statement(ident)[0][2][EUR] == 30
    if sys.platform == 'win32':
        # A Windows reader holds the original workbook against replacement by Excel's writer.
        with service.store.path(ident).open('rb'):
            amounts[2].fill('31,00')
            amounts[2].press('Enter')
            expect(amounts[2]).to_have_attribute('aria-invalid', 'true')
            expect(amounts[2]).to_be_focused()
            assert service.read_statement(ident)[0][2][EUR] == 30
    amounts[2].fill('-0,00')
    amounts[2].press('Enter')
    expect(amounts[2].locator('..').locator('.eur-check')).to_have_text('✓')
    expect(amounts[2]).to_be_focused()
    assert service.read_statement(ident)[0][2][EUR_CHECKED]
    # The pinned columns remain visible at both requested viewport widths.
    for width in (900, 1280):
        page.set_viewport_size({'width': width, 'height': 720})
        container = page.locator('.booking-scroll')
        container.evaluate('el => el.scrollLeft = el.scrollWidth')
        first = table.locator('th').nth(0).bounding_box()
        euro = table.locator('th').nth(2).bounding_box()
        bounds = container.bounding_box()
        assert first['x'] >= bounds['x'] - 1
        assert euro['x'] + euro['width'] <= bounds['x'] + bounds['width'] + 1
    page.get_by_role('button', name='Änderungen verwerfen', exact=True).click()
    expect(page.get_by_label(f'Notiz · {rows[0]["ID"]}', exact=True)).to_have_value('')
    expect(page.get_by_label(f'{EUR} · {rows[0]["ID"]}', exact=True)).to_have_value('12.75')


@pytest.mark.browser
def test_eur_enter_advances_only_through_filtered_rows(tmp_path, browser_session):
    from playwright.sync_api import expect
    service = ReceiptService(tmp_path / 'data')
    ident = seed_statement(service, tmp_path, rows=[[EUR], [10], [20], [30]])
    rows, _ = service.read_statement(ident)
    rows[0]['Person'] = rows[2]['Person'] = 'Henrik'
    service.save_statement(ident, rows)
    page, url = browser_session
    page.goto(url)
    page.get_by_role('table', name='Buchungen').wait_for()
    page.get_by_label('Person filtern', exact=True).click()
    page.get_by_role('option', name='Henrik', exact=True).click()
    first = page.get_by_label(f'{EUR} · {rows[0]["ID"]}', exact=True)
    last = page.get_by_label(f'{EUR} · {rows[2]["ID"]}', exact=True)
    first.press('Enter')
    expect(last).to_be_focused()
    assert not service.read_statement(ident)[0][1][EUR_CHECKED]


@pytest.mark.browser
def test_eigenbeleg_assigns_bastian_immediately_and_saves(tmp_path, browser_session):
    from playwright.sync_api import expect
    service = ReceiptService(tmp_path / 'data')
    ident = seed_statement(service, tmp_path)
    row = service.read_statement(ident)[0][0]
    page, url = browser_session
    page.goto(url)
    status = page.get_by_label(f'Status · {row["ID"]}', exact=True)
    person = page.get_by_label(f'Person · {row["ID"]}', exact=True)
    status.select_option('Eigenbeleg')
    expect(person).to_have_value('Bastian')
    page.get_by_text('Ungespeicherte Änderungen', exact=True).wait_for()
    person.select_option('Henrik')
    expect(person).to_have_value('Bastian')
    page.get_by_role('button', name='Änderungen speichern', exact=True).click()
    page.get_by_text('Alle Änderungen gespeichert', exact=True).wait_for()
    saved = service.read_statement(ident)[0][0]
    assert saved['Status'] == 'Eigenbeleg' and saved['Person'] == 'Bastian'


@pytest.mark.browser
def test_person_tasks_edit_mixed_statements_and_confirm_eur(tmp_path, browser_session):
    from playwright.sync_api import expect
    service = ReceiptService(tmp_path / 'data')
    first = seed_statement(service, tmp_path, name='A Bank', rows=[['Buchungstext', 'Betrag'], ['Shop', 10]])
    second = seed_statement(service, tmp_path, name='B Mastercard', rows=[['Valuta', EUR], ['2026-11-21', 20]])
    ids = []
    for ident in (first, second):
        rows, _ = service.read_statement(ident)
        rows[0]['Person'] = 'Henrik'
        ids.append(f'{ident}:{rows[0]["ID"]}')
        service.save_statement(ident, rows)
    page, url = browser_session
    page.goto(url)
    page.get_by_text('Aufgaben je Person', exact=True).click()
    page.get_by_label('Aufgaben für Person', exact=True).click()
    page.get_by_role('option', name='Henrik', exact=True).click()
    table = page.get_by_role('table', name='Buchungen')
    expect(table.locator('tbody tr')).to_have_count(2)
    assert table.locator('th').all_text_contents()[:3] == ['Status', 'Person', EUR]
    assert table.locator('[data-column="Abrechnung"] input').count() == 0
    assert table.locator('tbody [data-column="Abrechnung"]').all_text_contents() == ['A Bank', 'B Mastercard']
    assert table.locator(f'tr[data-id="{ids[0]}"] [data-column="{EUR}"] input').count() == 0
    note = page.get_by_label(f'Notiz · {ids[1]}', exact=True)
    note.fill('Entwurf aus anderer Abrechnung')
    euro = page.get_by_label(f'{EUR} · {ids[1]}', exact=True)
    euro.fill('22,50')
    euro.press('Enter')
    expect(euro.locator('..').locator('.eur-check')).to_have_text('✓')
    saved = service.read_statement(second)[0][0]
    assert saved[EUR] == 22.5 and saved[EUR_CHECKED]
    assert saved['Notiz'] == ''
    page.get_by_label(f'Status · {ids[0]}', exact=True).select_option('erledigt')
    expect(table.locator('tbody tr')).to_have_count(1)
    page.get_by_role('button', name='Änderungen speichern', exact=True).click()
    page.get_by_text('Alle Änderungen gespeichert', exact=True).wait_for()
    assert service.read_statement(first)[0][0]['Status'] == 'erledigt'
    saved = service.read_statement(second)[0][0]
    assert saved['Notiz'] == 'Entwurf aus anderer Abrechnung'
    assert saved[EUR] == 22.5 and saved[EUR_CHECKED]
    page.get_by_text('Abrechnung', exact=True).first.click()
    page.get_by_label('Abrechnung', exact=True).wait_for()
    assert page.get_by_label(f'Status · {ids[0].split(":")[1]}', exact=True).input_value() == 'erledigt'
