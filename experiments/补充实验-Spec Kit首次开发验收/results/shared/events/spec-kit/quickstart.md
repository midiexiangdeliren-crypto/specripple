# Quickstart: Activity Event Window Summarization

Validation guide for the `001-feature` summarization capability. Full contract details: [contracts/summarize.md](./contracts/summarize.md); entities and rules: [data-model.md](./data-model.md).

## Prerequisites

- Python 3 on PATH (Windows adapter: shell-only setup and test execution).
- No dependencies to install — the feature uses only the standard library.
- `app.py` at the repository root (unmodified during plan authoring; implemented in the `$speckit-implement` phase).

## 1. Run the quick smoke check

From the repository root:

```bash
python -c "
from app import summarize
print(summarize([('e1', 'alice', 'login', 5), ('e1', 'alice', 'login', 5), ('e2', 'bob', 'login', 20)], 0, 10))
"
```

Expected output once implemented:

```
{'alice': {'login': 1}}
```

(`e1` counted once despite the duplicate; `e2` excluded as out-of-window.)

## 2. Run the test suite

Tests are authored in the implementation phase as `tests/test_summarize.py`:

```bash
python -m pytest tests/ -v
```

Expected: all tests pass, exit code 0.

## 3. End-to-end validation scenarios

Each scenario maps to spec acceptance criteria and the contract; verify via pytest cases or the smoke command pattern above.

| # | Scenario | Input sketch | Expected |
|---|----------|--------------|----------|
| S1 | Window filtering, inclusive bounds (US1-1) | events at minutes 0, 5, 10 (in), 9→ out; window `0..10` | only in-window events counted |
| S2 | Per-user, per-kind counts (US1-2) | alice: 2×login, 1×logout; bob: 1×login | `{'alice': {'login': 2, 'logout': 1}, 'bob': {'login': 1}}` |
| S3 | Absent users omitted (US1-3) | user with zero in-window events | user not in result |
| S4 | Empty input (US1-4) | `summarize([], 0, 10)` | `{}` |
| S5 | Arrival-order independence (US2) | same batch shuffled vs sorted | identical `json.dumps(..., sort_keys=True)` |
| S6 | Duplicate IDs (US3) | same `event_id` repeated N times | counted exactly once |
| S7 | Distinct IDs, same content (US3-2) | two IDs, same user/kind/minute | both counted |
| S8 | Malformed entries skipped (US4) | mix valid rows with: wrong arity, missing fields, non-int minute (`True`, `"5"`), non-str user/kind | result equals counts of valid rows only; no exception |
| S9 | All malformed (US4-2) | every row bad | `{}`, no error |
| S10 | Inverted window (Edge) | `summarize(events, 10, 0)` | `{}` |
| S11 | Single-minute window (Edge) | `start == end == 5`; events at 4, 5, 6 | only minute-5 event counted |
| S12 | Duplicate ID with differing content (Edge) | first occurrence well-formed, later same ID different user/minute | first occurrence wins; counted once |

## 4. Success criteria check

- SC-001..SC-004: covered by scenarios S1–S12 (pytest assertions).
- SC-005 (thousands of events, imperceptible delay): optional sanity check —

```bash
python -c "
import time, random
from app import summarize
events = [(str(i), 'u%d' % (i % 100), 'k%d' % (i % 5), random.randint(0, 60)) for i in range(5000)]
t0 = time.perf_counter(); summarize(events, 0, 60); print('%.1f ms' % ((time.perf_counter() - t0) * 1000))
"
```

Expected: well under perceptible latency (single-digit to low-double-digit milliseconds on typical hardware).
