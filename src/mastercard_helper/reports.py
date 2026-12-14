"""Saved missing-receipt report, usable from Python or any interface."""
from io import BytesIO
from openpyxl import Workbook
from .storage import append
from .domain import EUR_CHECKED


def export_missing_receipts(service, person, selected):
    if person not in service.list_people():
        raise ValueError('Bitte eine Person auswählen.')
    wb = Workbook()
    ws = wb.active
    ws.title = 'Fehlende Belege'
    combined = []
    for entry in service.list_statements():
        if entry['ID'] in selected:
            rows, _ = service.read_statement(entry['ID'])
            combined.extend({'Abrechnung': entry['Name'], **r} for r in rows
                            if r['Person'] == person and r['Status'] in ['offen', 'angefragt'])
    columns = ['Abrechnung']
    for row in combined:
        for key in row:
            if key not in columns and key not in ('ID', EUR_CHECKED) and not key.startswith('Quelle:'):
                columns.append(key)
    if len(columns) == 1:
        columns += ['Status', 'Person', 'Notiz']
    append(ws, columns)
    for row in combined:
        append(ws, [row.get(k, '') for k in columns])
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = 24
    data = BytesIO()
    wb.save(data)
    wb.close()
    return data.getvalue(), len(combined)
