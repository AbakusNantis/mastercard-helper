"""Editable person workload across all statements, with drafts per workbook."""
from copy import deepcopy

import streamlit as st

from mastercard_helper.domain import STATUSES
from mastercard_helper.ui.booking_table import render_table


def load_tasks(service, entries):
    drafts, issues = {}, []
    for entry in entries:
        rows, warnings = service.read_statement(entry['ID'])
        drafts[entry['ID']] = rows
        issues.extend({**warning, 'Abrechnung': entry['Name']} for warning in warnings)
    st.session_state.task_drafts = drafts
    st.session_state.task_saved = deepcopy(drafts)
    st.session_state.task_issues = issues
    st.session_state.task_epoch = st.session_state.get('task_epoch', 0) + 1
    st.session_state.pop('task_error', None)


def tasks_dirty():
    return st.session_state.get('task_drafts') != st.session_state.get('task_saved')


def editor_key():
    return f"tasks_editor_{st.session_state.task_epoch}"


def apply_task_changes(service, changes):
    grouped = {}
    for ident, fields in (changes or {}).items():
        statement, booking = ident.split(':', 1)
        if statement not in st.session_state.task_drafts:
            raise ValueError('Unbekannte Abrechnung.')
        grouped.setdefault(statement, {})[booking] = {
            key: value for key, value in fields.items() if key != 'Abrechnung'
        }
    # Validate all changed workbooks before replacing any draft.
    updated = dict(st.session_state.task_drafts)
    for statement, edits in grouped.items():
        updated[statement] = service.apply_changes(updated[statement], edits)
    st.session_state.task_drafts = updated


def save_tasks(service, entries):
    try:
        pending = st.session_state.get(editor_key(), {})
        apply_task_changes(service, pending.get('changes'))
        for ident, rows in st.session_state.task_drafts.items():
            if rows != st.session_state.task_saved[ident]:
                service.save_statement(ident, rows)
                # If a later workbook is locked, retain progress and all remaining edits.
                st.session_state.task_saved[ident] = deepcopy(rows)
        load_tasks(service, entries)
        st.success('Änderungen gespeichert.')
        return True
    except Exception as exc:
        st.error(f'Speichern fehlgeschlagen. Noch nicht gespeicherte Änderungen bleiben erhalten: {exc}')
        return False


def person_task_rows(service, entries, drafts, person, status='Alle offenen', search=''):
    return service.person_tasks(entries, drafts, person=person,
                                status=None if status in ('Alle', 'Alle offenen') else status,
                                include_completed=status != 'Alle offenen', search=search)


def render_person_tasks(service, entries, people):
    if 'task_drafts' not in st.session_state:
        load_tasks(service, entries)
    for entry in entries:
        if entry['ID'] not in st.session_state.task_drafts:
            rows, issues = service.read_statement(entry['ID'])
            st.session_state.task_drafts[entry['ID']] = rows
            st.session_state.task_saved[entry['ID']] = deepcopy(rows)
            st.session_state.task_issues.extend({**issue, 'Abrechnung': entry['Name']} for issue in issues)
    if not entries:
        st.info('Noch keine Abrechnungen vorhanden. Lege PDFs in den Eingangsordner und starte den Import.')
        return

    filters = st.columns([1, 1, 2])
    person = filters[0].selectbox('Aufgaben für Person', [*people, 'Nicht zugewiesen'])
    status = filters[1].selectbox('Aufgabenstatus', ['Alle offenen', *STATUSES, 'Alle'])
    search = filters[2].text_input('Aufgaben durchsuchen')
    displayed = person_task_rows(service, entries, st.session_state.task_drafts,
                                 '' if person == 'Nicht zugewiesen' else person, status, search)
    st.caption(f'{len(displayed)} Buchungen angezeigt · aus allen {len(entries)} Abrechnungen')
    st.caption('Alle offenen umfasst offen, angefragt und Eigenbeleg. Änderungen bleiben auch beim Wechsel der Person im Entwurf.')

    def capture_changes(changes):
        try:
            apply_task_changes(service, changes)
            st.session_state.pop('task_error', None)
        except ValueError as exc:
            st.session_state.task_error = str(exc)

    def confirm_eur(payload):
        statement, booking = payload['id'].split(':', 1)
        amount = service.confirm_eur_amount(statement, booking, payload['value'])
        for key in ('task_drafts', 'task_saved'):
            st.session_state[key][statement] = service.reconcile_eur_confirmation(
                st.session_state[key][statement], booking, amount)
        st.session_state.pop('task_error', None)
        return amount

    if st.session_state.get('task_error'):
        st.error(st.session_state.task_error)
    if displayed:
        render_table(displayed, people, STATUSES, editor_key(), capture_changes, confirm_eur,
                     readonly=('Abrechnung',))
    else:
        st.info('Keine Buchungen für diese Filter.')

    save, discard, info = st.columns([1, 1, 3])
    if save.button('Änderungen speichern', type='primary', disabled=not tasks_dirty()):
        if save_tasks(service, entries):
            st.rerun()
    if discard.button('Änderungen verwerfen', disabled=not tasks_dirty()):
        load_tasks(service, entries)
        st.rerun()
    info.caption('Ungespeicherte Änderungen' if tasks_dirty() else 'Alle Änderungen gespeichert')
    st.caption('Änderungen speichern betrifft alle bearbeiteten Personen und Abrechnungen, auch ausgeblendete Buchungen. Vor dem Schließen des Browser-Tabs speichern.')
    st.caption('Betrag in EUR: Return speichert nur diesen Betrag samt Prüfbestätigung. Datumsänderungen als JJJJ-MM-TT eingeben.')
    if st.session_state.task_issues:
        with st.expander('Prüfhinweise aus allen Abrechnungen'):
            st.dataframe(st.session_state.task_issues, hide_index=True, width='stretch')
