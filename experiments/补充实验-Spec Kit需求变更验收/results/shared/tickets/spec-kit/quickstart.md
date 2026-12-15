# Quickstart: Newest-First Ordering Option for Ticket Queue

Validation guide for the `newest_first` flag in `app.py::list_tickets`.

## Prerequisites

- Python 3.8+
- pytest (`pip install pytest`)

## Run the tests

```bash
python -m pytest tests/ -v
```

Expected: all pre-existing tests still pass unchanged (backward compatibility) and all new tests pass, covering the scenarios below.

## Manual validation scenarios

### 1. Default behavior unchanged

Call `list_tickets(rows, 2)` and walk pages with `after=cur` on data mixing priorities and creation minutes.

Expected: ordering priority desc → created_minute asc → ticket ID asc; cursors, filters, and errors behave exactly as documented in `previous-spec/quickstart.md`.

### 2. Newest-first ordering

Call `list_tickets(rows, 2, newest_first=True)`.

Expected: priority desc, then later created_minute first; ties on (priority, minute) ordered by ticket ID **ascending** (same tie-break as default).

### 3. Newest-first cursor chain

Loop `ids, cur = list_tickets(rows, 2, newest_first=True, after=cur)` until `cur is None`.

Expected: every ticket exactly once, full sequence in newest-first order, identical on repeated runs — including with a `status` filter and after deleting the cursor's referenced ticket mid-walk.

### 4. Ordering-mismatch rejection

Take a cursor produced with `newest_first=True` and call `list_tickets(rows, 2, after=that_cursor)` (flag omitted), and the mirror case (default cursor with `newest_first=True`).

Expected: `ValueError` both ways. A pre-change cursor (no `nf` field) used without the flag is NOT an error — it paginates as before.

### 5. Error cases (unchanged surface)

- `list_tickets(rows, 0)` → `ValueError`.
- `list_tickets(rows, 2, after="!!!not-a-cursor!!!")` → `ValueError`.
- `list_tickets(rows, 2, status="no-such-status")` → `([], None)` (not an error).

## References

- Contract details: `specs/001-feature/contracts/list_tickets.md`
- Data model & cursor semantics: `specs/001-feature/data-model.md`
- Previous behavior baseline: `previous-spec/quickstart.md`
