export default function ({ parentElement, data, setStateValue, setTriggerValue }) {
    const EUR = 'Betrag in EUR';
    const CHECKED = 'Betrag in EUR geprüft';
    const table = parentElement.querySelector('table');
    // Keep controls and focus across reruns; match responses to the originating Enter key.
    const context = table.bookingContext ??= { changes: {}, signature: null, pending: null };
    context.send = setStateValue;
    context.confirm = setTriggerValue;
    const updateColors = tr => {
        const status = tr.querySelector('[data-column="Status"] select');
        const person = tr.querySelector('[data-column="Person"] select');
        status.dataset.color = status.value === 'erledigt' ? 'green'
            : status.value === 'angefragt' || person.value ? 'orange' : 'red';
        person.dataset.color = person.value ? 'orange' : '';
    };
    const emit = (id, column, value) => {
        context.changes[id] ??= {};
        context.changes[id][column] = value;
        context.send('changes', structuredClone(context.changes));
    };
    const width = column => column === 'Status' ? 120 : column === 'Person' || column === EUR ? 140
        : column === 'Notiz' ? 180 : /datum|date/i.test(column) ? 120
        : /text|zweck|beschreibung|erläuterung|händler/i.test(column) ? 260 : 140;
    const pinCell = (cell, column) => {
        if (!data.pinned.includes(column)) return;
        cell.dataset.pinned = 'true';
        cell.style.left = `${data.pinned.slice(0, data.pinned.indexOf(column)).reduce((sum, c) => sum + width(c), 0)}px`;
    };
    const signature = JSON.stringify([data.columns, data.rows.map(row => row.ID), data.people, data.statuses]);
    if (context.signature !== signature) {
        context.signature = signature;
        table.replaceChildren();
        table.style.width = `${data.columns.reduce((sum, c) => sum + width(c), 0)}px`;
        const group = document.createElement('colgroup');
        for (const column of data.columns) {
            const col = document.createElement('col');
            col.style.width = `${width(column)}px`;
            group.append(col);
        }
        table.append(group);
        const header = table.createTHead().insertRow();
        for (const column of data.columns) {
            const th = document.createElement('th');
            th.textContent = column;
            pinCell(th, column);
            header.append(th);
        }
        const body = table.createTBody();
        for (const row of data.rows) {
            const tr = body.insertRow();
            tr.dataset.id = row.ID;
            for (const column of data.columns) {
                const td = tr.insertCell();
                td.dataset.column = column;
                pinCell(td, column);
                if (data.readonly.includes(column) || !(column in row)
                    || column.startsWith('Quelle:') || column === 'Prüfhinweise') {
                    td.classList.add('readonly');
                    td.textContent = row[column] ?? '';
                    continue;
                }
                let control;
                if (column === 'Status' || column === 'Person') {
                    control = document.createElement('select');
                    for (const value of column === 'Status' ? data.statuses : ['', ...data.people]) {
                        const option = document.createElement('option');
                        option.value = value;
                        option.textContent = value || 'Nicht zugewiesen';
                        control.append(option);
                    }
                } else {
                    control = document.createElement('input');
                    // Text keeps German decimal commas and unclear original values visible.
                    control.type = column !== EUR && data.numeric.includes(column) && typeof row[column] !== 'string' ? 'number' : 'text';
                    if (column === EUR || data.numeric.includes(column)) control.inputMode = 'decimal';
                    if (control.type === 'number') control.step = 'any';
                }
                control.value = row[column] ?? '';
                control.setAttribute('aria-label', `${column} · ${row.ID}`);
                control.addEventListener('change', () => {
                    if (!control.checkValidity()) return;
                    const value = control.type === 'number'
                        ? (control.value === '' ? null : control.valueAsNumber) : control.value;
                    const status = tr.querySelector('[data-column="Status"] select');
                    if (status.value === 'Eigenbeleg' && (column === 'Status' || column === 'Person')) {
                        tr.querySelector('[data-column="Person"] select').value = 'Bastian';
                        context.changes[row.ID] ??= {};
                        context.changes[row.ID].Person = 'Bastian';
                    }
                    updateColors(tr);
                    emit(row.ID, column, status.value === 'Eigenbeleg' && column === 'Person' ? 'Bastian' : value);
                });
                td.append(control);
                if (column === EUR) {
                    const marker = document.createElement('span');
                    marker.className = 'eur-check';
                    td.append(marker);
                    const error = document.createElement('span');
                    error.className = 'eur-error';
                    error.setAttribute('role', 'alert');
                    td.append(error);
                    control.addEventListener('input', () => {
                        marker.textContent = '○';
                        error.textContent = '';
                        control.removeAttribute('aria-invalid');
                    });
                    control.addEventListener('keydown', event => {
                        if (event.key !== 'Enter' || event.isComposing) return;
                        event.preventDefault();
                        event.stopPropagation();
                        if (event.repeat || context.pending) return;
                        const request = crypto.randomUUID();
                        const next = tr.nextElementSibling?.dataset.id ?? row.ID;
                        context.pending = { request, id: row.ID, next, control };
                        error.textContent = '';
                        control.readOnly = true;
                        marker.textContent = '…';
                        emit(row.ID, EUR, control.value);
                        context.confirm('confirm', { request, id: row.ID, value: control.value });
                    });
                }
            }
        }
    }
    const byId = new Map(data.rows.map(row => [row.ID, row]));
    for (const tr of table.tBodies[0].rows) {
        const row = byId.get(tr.dataset.id);
        for (const td of tr.cells) {
            const control = td.querySelector('input, select');
            const column = td.dataset.column;
            const value = row[column] ?? '';
            const pending = context.changes[row.ID]?.[column];
            if (column === EUR && control) {
                const marker = td.querySelector('.eur-check');
                const waiting = context.pending?.id === row.ID;
                control.readOnly = waiting;
                marker.textContent = waiting ? '…' : row[CHECKED] ? '✓' : '○';
                marker.title = row[CHECKED] ? 'Manuell geprüft und gespeichert' : 'Noch nicht manuell geprüft';
            }
            if (pending !== undefined && String(pending) !== String(value)) continue;
            if (control && parentElement.activeElement !== control && control.value !== String(value)) control.value = value;
        }
        updateColors(tr);
    }
    const ack = data.confirmation;
    if (context.pending && ack?.request === context.pending.request) {
        const pending = context.pending;
        context.pending = null;
        pending.control.readOnly = false;
        const currentRow = [...table.tBodies[0].rows].find(tr => tr.dataset.id === ack.id);
        const current = currentRow?.querySelector('[data-column="Betrag in EUR"] input') ?? pending.control;
        current.readOnly = false;
        const cell = current.closest('td');
        if (ack.ok) {
            current.value = ack.amount;
            cell.querySelector('.eur-check').textContent = '✓';
            emit(ack.id, EUR, ack.amount);
            const nextRow = [...table.tBodies[0].rows].find(tr => tr.dataset.id === pending.next)
                ?? currentRow?.nextElementSibling ?? currentRow;
            const next = nextRow?.querySelector('[data-column="Betrag in EUR"] input');
            if (next) {
                next.focus({ preventScroll: true });
                next.select();
                const bounds = next.getBoundingClientRect();
                if (bounds.bottom > window.innerHeight || bounds.top < 0) next.scrollIntoView({ block: 'nearest', inline: 'nearest' });
            }
        } else {
            cell.querySelector('.eur-error').textContent = ack.error;
            cell.querySelector('.eur-check').textContent = '○';
            current.setAttribute('aria-invalid', 'true');
            current.focus({ preventScroll: true });
        }
    }
}
