"""Pure receipt rules; no file access and no UI imports."""
from copy import deepcopy
from datetime import date, datetime
import json
import math
import re

STATUSES = ['offen', 'angefragt', 'Eigenbeleg', 'erledigt']
OWN_RECEIPT_PERSON = 'Bastian'
EUR = 'Betrag in EUR'
EUR_CHECKED = 'Betrag in EUR geprüft'
TRACKING_FIELDS = ('ID', 'Status', 'Person', 'Notiz', 'Korrekturen', EUR_CHECKED)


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
        row[EUR_CHECKED] = state.get(EUR_CHECKED) is True
        rows.append(row)
    return rows


def filter_bookings(rows, *, status=None, person=None, search=''):
    """None means any person; an empty string means no assigned person."""
    return deepcopy([row for row in rows
                     if (status is None or row['Status'] == status)
                     and (person is None or row['Person'] == person)
                     and (not search or search.casefold() in ' '.join(str(v) for v in row.values()).casefold())])


def person_tasks(entries, drafts, *, person, status=None, include_completed=False, search=''):
    """Combine a person's drafts; qualify booking IDs with their statement identity."""
    combined = []
    for entry in entries:
        for row in filter_bookings(drafts[entry['ID']], person=person, status=status):
            if not include_completed and row['Status'] == 'erledigt':
                continue
            combined.append({**row, 'ID': f"{entry['ID']}:{row['ID']}", 'Abrechnung': entry['Name']})
    return filter_bookings(combined, search=search)


def apply_changes(rows, changes):
    """Return a new draft; source columns and booking identities are immutable."""
    result = deepcopy(rows)
    by_id = {row['ID']: row for row in result}
    for ident, fields in (changes or {}).items():
        if ident not in by_id:
            raise ValueError('Unbekannte Buchungs-ID.')
        for name, value in fields.items():
            if name in by_id[ident] and name not in ('ID', EUR_CHECKED) and not name.startswith('Quelle:') and name != 'Prüfhinweise':
                if name == EUR and not same_amount(by_id[ident][name], value):
                    by_id[ident][EUR_CHECKED] = False
                by_id[ident][name] = value
        if by_id[ident]['Status'] == 'Eigenbeleg':
            by_id[ident]['Person'] = OWN_RECEIPT_PERSON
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


def same_amount(left, right):
    try:
        return numeric_correction(left, EUR) == numeric_correction(right, EUR)
    except ValueError:
        return left == right


def prepare_tracking(original, states, rows, people, *, confirmed_ids=()):
    date_columns = {key for raw in original for key, value in raw.items()
                    if isinstance(value, (date, datetime)) or isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value)}
    number_columns = {key for raw in original for key, value in raw.items()
                      if isinstance(value, (int, float)) and not isinstance(value, bool)}
    number_columns.add(EUR)
    by_id = {r['ID']: r for r in rows}
    expected_ids = {row['ID'] for row in states}
    if (len(original) != len(states) or len(rows) != len(states)
            or len(by_id) != len(states) or set(by_id) != expected_ids):
        raise ValueError('Buchungen dürfen nicht hinzugefügt oder entfernt werden.')
    output = []
    persisted = merge_bookings(original, states)
    for raw, state, saved in zip(original, states, persisted):
        row = dict(by_id[state['ID']])
        if row['Status'] == 'Eigenbeleg':
            row['Person'] = OWN_RECEIPT_PERSON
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
        checked = (row.get(EUR_CHECKED) is True and saved[EUR_CHECKED]
                   and same_amount(row.get(EUR), saved.get(EUR)))
        if state['ID'] in confirmed_ids:
            numeric_correction(row.get(EUR), EUR)
            checked = True
        output.append([state['ID'], row['Status'], row['Person'], row['Notiz'],
                       json.dumps(corrections, ensure_ascii=False, allow_nan=False), checked])
    return output
