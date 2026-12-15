# Quickstart: Ticket Queue Cursor Pagination

Validation guide for the cursor-paginated ticket queue in `app.py`.

## Prerequisites

- Python 3.8+
- pytest (`pip install pytest`)

## Run the tests

```bash
python -m pytest tests/ -v
```

Expected: all tests pass, covering ordering, cursor chaining, tie determinism, status filtering, and error cases defined in the contract (`specs/001-feature/contracts/list_tickets.md`).

## Manual validation scenarios

### 1. Ordering + first page

Prepare rows mixing priorities and creation minutes; call `list_tickets(rows, 2)`.

Expected: IDs ordered by priority descending, then created_minute ascending; a non-`None` next cursor unless fewer than 2 rows total.

### 2. Cursor chain, no gaps

Loop: `ids, cur = list_tickets(rows, 2, after=cur)` until `cur is None`. Concatenate the `ids`.

Expected: every ticket appears exactly once; sequence is fully sorted by the rule above; identical on repeated runs (including rows that tie on priority AND created_minute).

### 3. Status filter

Call with `status="open"`.

Expected: only `open` tickets across all pages; same ordering/cursor rules as scenario 2 applied to the filtered set.

### 4. Error cases

- `list_tickets(rows, 0)` → `ValueError`.
- `list_tickets(rows, 2, after="!!!not-a-cursor!!!")` → `ValueError`.
- `list_tickets(rows, 2, status="no-such-status")` → `([], None)` (not an error).

## References

- Contract details: `specs/001-feature/contracts/list_tickets.md`
- Data model & cursor semantics: `specs/001-feature/data-model.md`
