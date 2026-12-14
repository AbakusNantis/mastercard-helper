"""Stable HTML controls: native selects open on the first click."""
from importlib.resources import files

import streamlit as st
from mastercard_helper.domain import EUR, EUR_CHECKED

ASSETS = files('mastercard_helper.ui').joinpath('assets')
table_component = st.components.v2.component(
    'booking_table',
    html='<div class="booking-scroll"><table aria-label="Buchungen"></table></div>',
    css=(ASSETS / 'table.css').read_text(encoding='utf-8'),
    js=(ASSETS / 'table.js').read_text(encoding='utf-8'),
)


def render_table(rows, people, statuses, key, on_change, on_confirm, *, readonly=()):
    all_columns = dict.fromkeys(c for row in rows for c in row)
    pinned = ['Status', 'Person'] + ([EUR] if EUR in all_columns else [])
    columns = pinned + [c for c in all_columns if c not in [*pinned, 'ID', EUR_CHECKED, 'Notiz']] + ['Notiz']
    numeric = [c for c in columns if any(isinstance(r.get(c), (int, float)) for r in rows)]

    def changed():
        on_change(st.session_state[key].get('changes'))

    def confirmed():
        request = st.session_state[key].get('confirm')
        if not request:
            return
        previous = st.session_state.get(key + '_ack')
        if previous and previous['request'] == request['request']:
            return
        try:
            amount = on_confirm(request)
            ack = {'request': request['request'], 'id': request['id'], 'ok': True, 'amount': amount}
        except Exception as exc:
            ack = {'request': request['request'], 'id': request['id'], 'ok': False,
                   'error': f'Betrag nicht gespeichert: {exc}'}
        st.session_state[key + '_ack'] = ack

    return table_component(
        data={'rows': rows, 'columns': columns, 'people': people, 'statuses': statuses, 'numeric': numeric,
              'pinned': pinned, 'readonly': list(readonly),
              'confirmation': st.session_state.get(key + '_ack')},
        default={'changes': {}}, key=key, on_changes_change=changed, on_confirm_change=confirmed,
        height='content', width='stretch',
    )
