"""Stable HTML controls: native selects open on the first click."""
from importlib.resources import files

import streamlit as st

ASSETS = files('mastercard_helper.ui').joinpath('assets')
table_component = st.components.v2.component(
    'booking_table',
    html='<div class="booking-scroll"><table aria-label="Buchungen"></table></div>',
    css=(ASSETS / 'table.css').read_text(encoding='utf-8'),
    js=(ASSETS / 'table.js').read_text(encoding='utf-8'),
)


def render_table(rows, people, statuses, key, on_change):
    columns = ['Status', 'Person', 'Notiz'] + [c for c in rows[0] if c not in ['ID', 'Status', 'Person', 'Notiz']]
    numeric = [c for c in columns if any(isinstance(r.get(c), (int, float)) for r in rows)]

    def changed():
        on_change(st.session_state[key].get('changes'))

    return table_component(
        data={'rows': rows, 'columns': columns, 'people': people, 'statuses': statuses, 'numeric': numeric},
        default={'changes': {}}, key=key, on_changes_change=changed,
        height='content', width='stretch',
    )
