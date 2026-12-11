"""Pure receipt rules; no file access and no UI imports."""
from copy import deepcopy
from datetime import date, datetime
import json
import math
import re

STATUSES = ['offen', 'angefragt', 'erledigt']


def merge_bookings(source, tracking):
    if len(source) != len(tracking):
        raise ValueError('Buchungen und Bearbeitungsdaten passen nicht zusammen.')
    rows = []
    for raw, state in zip(source, tracking):
        row = {**raw, **json.loads(state.get('Korrekturen') or '{}')}
        for key, value in row.items():
            if isinstance(value, (date, datetime)):
                row[key] = value.strftime('%Y-%m-%d')
        row.update({key: state.get(key) or '' for key in ('ID', 'Status', 'Person', 'Notiz')})
        rows.append(row)
    return rows


def filter_bookings(rows, *, status=None, person=None, search=''):
    """None means any person; an empty string means no assigned person."""
    return deepcopy([row for row in rows
                     if (status is None or row['Status'] == status)
                     and (person is None or row['Person'] == person)
                     and (not search or search.casefold() in ' '.join(str(v) for v in row.values()).casefold())])


def apply_changes(rows, changes):
    """Return a new draft; source columns and booking identities are immutable."""
    result = deepcopy(rows)
    by_id = {row['ID']: row for row in result}
    for ident, fields in (changes or {}).items():
        if ident not in by_id:
            raise ValueError('Unbekannte Buchungs-ID.')
        for name, value in fields.items():
            if name in by_id[ident] and name != 'ID' and not name.startswith('Quelle:') and name != 'Prüfhinweise':
                by_id[ident][name] = value
    return result


def complete_all(rows):
    result = deepcopy(rows)
    for row in result:
        row['Status'] = 'erledigt'
    return result


def has_changes(rows, saved):
    return rows != saved


def open_count(rows):
    return sum(row['Status'] != 'erledigt' for row in rows)


def numeric_correction(value, column):
    """Accept decimal commas and statement-style trailing signs on edited values."""
    if isinstance(value, str):
        number = re.sub(r'\s+', '', value)
        trailing = number[-1:] if number[-1:] in ('+', '-') else ''
        if trailing:
            number = number[:-1]
            if number.startswith(('+', '-')):
                raise ValueError(f'{column}: Widersprüchliche Vorzeichen.')
        if ',' in number:
            if '.' in number and number.rfind('.') > number.rfind(','):
                number = number.replace(',', '')
            else:
                number = number.replace('.', '').replace(',', '.')
        if not re.fullmatch(r'[+-]?\d+(?:\.\d+)?', number):
            raise ValueError(f'{column}: Bitte einen gültigen Zahlenwert eingeben.')
        value = float(number) * (-1 if trailing == '-' else 1)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{column}: Bitte einen gültigen Zahlenwert eingeben.')
    return value


def prepare_tracking(original, states, rows, people):
    date_columns = {key for raw in original for key, value in raw.items()
                    if isinstance(value, (date, datetime)) or isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value)}
    number_columns = {key for raw in original for key, value in raw.items()
                      if isinstance(value, (int, float)) and not isinstance(value, bool)}
    by_id = {r['ID']: r for r in rows}
    expected_ids = {row['ID'] for row in states}
    if (len(original) != len(states) or len(rows) != len(states)
            or len(by_id) != len(states) or set(by_id) != expected_ids):
        raise ValueError('Buchungen dürfen nicht hinzugefügt oder entfernt werden.')
    output = []
    for raw, state in zip(original, states):
        row = by_id[state['ID']]
        if row['Status'] not in STATUSES or row['Person'] not in ['', *people]:
            raise ValueError('Ungültiger Status oder unbekannte Person.')
        corrections = {}
        for key, value in raw.items():
            if key.startswith('Quelle:') or key == 'Prüfhinweise':
                continue
            edited = row.get(key)
            if isinstance(value, (date, datetime)):
                value = value.strftime('%Y-%m-%d')
            # Imported values can deliberately remain text when extraction is uncertain.
            # Tracking changes must not require correcting unrelated original data.
            if edited == value:
                continue
            if edited not in (None, '') and key in date_columns:
                try:
                    date.fromisoformat(str(edited))
                except ValueError:
                    raise ValueError(f'{key}: Bitte ein gültiges Datum als JJJJ-MM-TT eingeben.')
            if edited not in (None, '') and key in number_columns:
                edited = numeric_correction(edited, key)
            if edited != value:
                if isinstance(edited, (date, datetime)):
                    edited = edited.isoformat()
                corrections[key] = edited
        output.append([state['ID'], row['Status'], row['Person'], row['Notiz'],
                       json.dumps(corrections, ensure_ascii=False, allow_nan=False)])
    return output
