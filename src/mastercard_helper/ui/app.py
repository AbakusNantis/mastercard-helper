from copy import deepcopy

import streamlit as st

from mastercard_helper.importer import ImportJob
from mastercard_helper.domain import STATUSES
from mastercard_helper.service import ReceiptService
from mastercard_helper.config import load_settings
from mastercard_helper.ui.booking_table import render_table
from mastercard_helper.ui.person_tasks import load_tasks, render_person_tasks, save_tasks, tasks_dirty

@st.cache_resource
def import_job():
    return ImportJob()


def load_draft(service, ident):
    rows, issues = service.read_statement(ident)
    st.session_state.active = ident
    st.session_state.draft = rows
    st.session_state.saved = deepcopy(rows)
    st.session_state.issues = issues
    st.session_state.epoch = st.session_state.get('epoch', 0) + 1
    st.session_state.pop('confirm_complete', None)
    st.session_state.pop('edit_error', None)


def dirty():
    return ReceiptService.has_changes(st.session_state.get('draft'), st.session_state.get('saved'))


def save_draft(service):
    try:
        # A save click can arrive in the same event batch as the last cell edit.
        key = f"editor_{st.session_state.active}_{st.session_state.epoch}"
        if key in st.session_state:
            changes = st.session_state[key].get('changes')
            st.session_state.draft = service.apply_changes(st.session_state.draft, changes)
        service.save_statement(st.session_state.active, st.session_state.draft)
        load_draft(service, st.session_state.active)
        st.success('Änderungen gespeichert.')
        return True
    except Exception as exc:
        st.error(f'Speichern fehlgeschlagen. Änderungen bleiben erhalten: {exc}')
        return False


def main(settings=None, service=None):
    settings = settings or load_settings()
    st.set_page_config(page_title='Belegübersicht', page_icon='📋', layout='wide')
    st.title('Belegübersicht')
    st.caption('Mastercard und Bankkonto · fehlende Belege im Blick')


    try:
        service = service or ReceiptService(settings.data_dir)
        entries = service.list_statements()
        people = service.list_people()
    except Exception as exc:
        st.error(f'Excel-Daten konnten nicht geöffnet werden: {exc}')
        st.stop()

    render_import(service, settings)
    selected_view = st.radio('Ansicht', ['Abrechnung', 'Aufgaben je Person'], horizontal=True)
    current_view = st.session_state.setdefault('active_view', 'Abrechnung')
    if selected_view != current_view:
        changed = tasks_dirty() if current_view == 'Aufgaben je Person' else dirty()
        if changed:
            st.warning('Die bisherige Ansicht enthält ungespeicherte Änderungen. Bitte vor dem Wechsel speichern oder verwerfen.')
            save, discard = st.columns(2)
            if save.button('Speichern und Ansicht wechseln'):
                saved = save_tasks(service, entries) if current_view == 'Aufgaben je Person' else save_draft(service)
                if saved:
                    st.rerun()
            if discard.button('Verwerfen und Ansicht wechseln'):
                if current_view == 'Aufgaben je Person':
                    load_tasks(service, entries)
                else:
                    load_draft(service, st.session_state.active)
                st.rerun()
            st.stop()
        if selected_view == 'Aufgaben je Person':
            load_tasks(service, entries)
        elif 'active' in st.session_state:
            load_draft(service, st.session_state.active)
        st.session_state.active_view = selected_view
    if selected_view == 'Aufgaben je Person':
        render_person_tasks(service, entries, people)
    else:
        render_statement(service, entries, people)
    render_export(service, entries, people)
    render_people(service)


def render_import(service, settings):
    job = import_job()
    with st.expander('PDFs importieren'):
        if settings.import_error:
            st.info(settings.import_error)
        if settings.paths_error:
            st.error(settings.paths_error)
        if settings.paths:
            for label, folder in [('Mastercard', settings.paths.mastercard),
                                  ('Kontoauszüge', settings.paths.kontoauszuege),
                                  ('DATEV-Export (Eingabe, noch ohne Verarbeitung)', settings.paths.datev_export)]:
                st.text(f'{label}: {folder}')
        elif not settings.paths_error:
            st.write('PDF-Eingang (bisherige Konfiguration):')
            st.code(str(service.inbox), language=None)
        running, _ = job.snapshot()
        if st.button('Eingangsordner importieren', disabled=running or settings.pdf_import is None or bool(settings.paths_error)):
            job.start(service, settings.pdf_import,
                      input_dirs=settings.paths.input_dirs if settings.paths else None)

        @st.fragment(run_every=2)
        def import_status():
            active, messages = job.snapshot()
            if active:
                st.info('Import läuft. Du kannst bestehende Buchungen weiter bearbeiten.')
            if messages:
                st.code(messages[-16000:], language=None)
            if not active and messages:
                if st.button('Abrechnungsauswahl aktualisieren'):
                    st.rerun(scope='app')
        import_status()



def render_statement(service, entries, people):
    def capture_changes(changes):
        try:
            st.session_state.draft = service.apply_changes(st.session_state.draft, changes)
            st.session_state.pop('edit_error', None)
        except ValueError as exc:
            st.session_state.edit_error = str(exc)

    if entries:
        names = {r['ID']: r['Name'] for r in entries}
        selected = st.selectbox('Abrechnung', list(names), format_func=lambda ident: f'{names[ident]} · {ident[:6]}',
                                key='statement_selection')
        if 'active' not in st.session_state:
            load_draft(service, selected)
        if selected != st.session_state.active:
            if dirty():
                st.warning('Die bisherige Abrechnung enthält ungespeicherte Änderungen. Bitte vor dem Wechsel speichern oder verwerfen.')
                left, right = st.columns(2)
                if left.button('Speichern und wechseln') and save_draft(service):
                    load_draft(service, selected)
                    st.rerun()
                if right.button('Verwerfen und wechseln'):
                    load_draft(service, selected)
                    st.rerun()
                st.stop()
            load_draft(service, selected)

        ident = st.session_state.active
        if st.session_state.get('edit_error'):
            st.error(st.session_state.edit_error)
        issues = st.session_state.issues
        errors = sum(i.get('Schwere') == 'error' for i in issues)
        warnings = sum(i.get('Schwere') == 'warning' for i in issues)
        if errors:
            st.error(f'Die PDF-Erkennung meldet {errors} Prüfprobleme. Bitte Prüfhinweise und Originalwerte kontrollieren.')
        elif warnings:
            st.warning(f'Die PDF-Erkennung meldet {warnings} Warnungen. Details unter „Prüfhinweise und Originaldaten“.')
        with st.expander('Abrechnung umbenennen'):
            name = st.text_input('Listenname', value=names[ident], key=f'name_{ident}')
            if st.button('Namen speichern'):
                try:
                    service.rename_statement(ident, name)
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

        rows = st.session_state.draft
        if st.button('Alle Buchungen auf erledigt setzen',
                     disabled=not service.open_count(rows)):
            st.session_state.confirm_complete = ident
        if st.session_state.get('confirm_complete') == ident:
            st.warning(f'Wirklich alle {len(rows)} Buchungen in „{names[ident]}“ auf erledigt setzen? '
                       'Dies gilt auch für Buchungen, die durch Filter ausgeblendet sind. '
                       'Danach bitte die Änderungen speichern.')
            confirm, cancel = st.columns(2)
            if confirm.button('Ja, alle auf erledigt setzen', type='primary'):
                st.session_state.draft = service.complete_all(rows)
                # Discard the component's accumulated edits so old status values cannot return.
                st.session_state.epoch += 1
                st.session_state.pop('confirm_complete', None)
                st.rerun()
            if cancel.button('Abbrechen'):
                st.session_state.pop('confirm_complete', None)
                st.rerun()
        filters = st.columns([1, 1, 2])
        status = filters[0].selectbox('Status filtern', ['Alle', *STATUSES])
        person = filters[1].selectbox('Person filtern', ['Alle', 'Nicht zugewiesen', *people])
        search = filters[2].text_input('Buchungen durchsuchen')
        displayed = service.filter_bookings(rows, status=None if status == 'Alle' else status,
                                            person=None if person == 'Alle' else '' if person == 'Nicht zugewiesen' else person,
                                            search=search)
        st.caption(f"{service.open_count(rows)} von {len(rows)} Buchungen offen · {len(displayed)} angezeigt")
        if displayed:
            key = f'editor_{ident}_{st.session_state.epoch}'
            def confirm_eur(payload):
                amount = service.confirm_eur_amount(ident, payload['id'], payload['value'])
                st.session_state.draft = service.reconcile_eur_confirmation(st.session_state.draft, payload['id'], amount)
                st.session_state.saved = service.reconcile_eur_confirmation(st.session_state.saved, payload['id'], amount)
                st.session_state.pop('edit_error', None)
                return amount
            render_table(displayed, people, STATUSES, key, capture_changes, confirm_eur)
        else:
            st.info('Keine Buchungen für diese Filter.')

        a, b, c = st.columns([1, 1, 3])
        if a.button('Änderungen speichern', type='primary', disabled=not dirty()):
            save_draft(service)
        if b.button('Änderungen verwerfen', disabled=not dirty()):
            load_draft(service, ident)
            st.rerun()
        c.caption('Ungespeicherte Änderungen' if dirty() else 'Alle Änderungen gespeichert')
        st.caption('Datumsangaben bei Korrekturen als JJJJ-MM-TT eingeben. Vor dem Schließen des Browser-Tabs speichern.')
        st.caption('Betrag in EUR: Return speichert nur diesen Betrag samt Prüfbestätigung und springt zur nächsten Zeile. ✓ = manuell geprüft.')

        with st.expander('Prüfhinweise und Originaldaten'):
            if issues:
                st.dataframe(issues, hide_index=True, width='stretch')
            else:
                st.info('Keine Prüfhinweise vorhanden.')
            st.download_button('Arbeitsmappe mit Originalwerten herunterladen', service.workbook_bytes(ident),
                               file_name=f'abrechnung_{ident[:8]}.xlsx',
                               mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    else:
        st.info('Noch keine Abrechnungen vorhanden. Lege PDFs in den Eingangsordner und starte den Import.')



def render_export(service, entries, people):
    st.divider()
    with st.expander('Fehlende Belege je Person exportieren', expanded=bool(entries)):
        export_person = st.selectbox('Belege anfordern von', people)
        chosen = st.multiselect('Abrechnungen für den Export', [r['ID'] for r in entries],
                                default=[r['ID'] for r in entries],
                                format_func=lambda value: next(r['Name'] for r in entries if r['ID'] == value))
        st.caption('Enthält gespeicherte Buchungen mit Status offen oder angefragt. Ungespeicherte Änderungen werden nicht exportiert.')
        try:
            data, count = service.export_missing_receipts(export_person, chosen)
            st.download_button(f'Excel herunterladen · {count} fehlende Belege', data,
                               file_name=f'fehlende_belege_{people.index(export_person) + 1}.xlsx',
                               mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', disabled=not chosen)
        except Exception as exc:
            st.error(f'Export fehlgeschlagen: {exc}')



def render_people(service):
    with st.expander('Person hinzufügen'):
        with st.form('person_form', clear_on_submit=True):
            name = st.text_input('Name')
            if st.form_submit_button('Person hinzufügen'):
                try:
                    service.add_person(name)
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))


if __name__ == '__main__':
    main()
