# Quickstart: Kind-Filtered Event Summarization

Validation guide for the `001-feature` kind-filtering change. Full contract: [contracts/summarize.md](./contracts/summarize.md); entities and pipeline: [data-model.md](./data-model.md).

## Prerequisites

- Python 3 on PATH (Windows adapter: shell-only setup and test execution).
- No dependencies to install — the feature uses only the standard library.
- `app.py` at the repository root (unmodified during plan authoring; implemented in the `$speckit-implement` phase).

## 1. Run the quick smoke check

From the repository root:

```bash
python -c "
from app import summarize
print(summarize([('e1', 'alice', 'login', 5), ('e2', 'alice', 'logout', 7)], 0, 10, kinds={'login'}))
print(summarize([('e1', 'alice', 'logout', 5), ('e1', 'alice', 'login', 5)], 0, 10, kinds={'login'}))
print(summarize([('e1', 'alice', 'login', 5)], 0, 10, kinds=set()))
"
```

Expected output once implemented:

```
{'alice': {'login': 1}}
{'alice': {'login': 1}}
{}
```

(First: logout filtered out. Second: filter-before-dedup — the unselected logout occurrence does not suppress the selected login occurrence. Third: empty kinds → empty summary.)

## 2. Run the test suite

Tests are extended in the implementation phase as `tests/test_summarize.py`:

```bash
python -m pytest tests/ -v
```

Expected: all tests pass, exit code 0.

## 3. End-to-end validation scenarios

Each scenario maps to spec acceptance criteria and the contract; verify via pytest cases or the smoke command pattern above.

| # | Scenario | Input sketch | Expected |
|---|----------|--------------|----------|
| S101 | Restrict to one kind (US1-1) | login + logout events in window, `kinds={'login'}` | only login counts; no logout key |
| S102 | Multiple selected kinds (US1-2) | alice login+logout, bob login; `kinds={'login','logout'}` | full counts for selected kinds only |
| S103 | No event matches selection (US1-3) | batch of logout events, `kinds={'login'}` | `{}` |
| S104 | Omitted argument preserves behavior (US2-1) | established previous-spec scenarios S1–S12 without `kinds` | identical to pre-change results |
| S105 | Explicit `kinds=None` ≡ omitted (US2-2) | same batch called both ways | identical results |
| S106 | Dedup unchanged without kinds (US2-3) | duplicate IDs, no `kinds` | first well-formed occurrence wins, counted once |
| S107 | Unselected occurrence does not suppress selected same-ID (US3-1) | `("e1","alice","logout",5)` then `("e1","alice","login",5)`, `kinds={'login'}` | login counted once |
| S108 | Dedup among selected occurrences (US3-2) | `("e1","alice","login",5)` twice, `kinds={'login'}` | counted once |
| S109 | Unselected-only ID not counted (US3-3) | only `("e3","alice","logout",5)`, `kinds={'login'}` | not counted; a later selected-kind occurrence of `e3` would count |
| S110 | Empty kinds (US4-1/2) | any valid batch, `kinds=set()` | `{}`, no error |
| S111 | Malformed rows unchanged with kinds (Edge) | mix valid + malformed rows, `kinds={'login'}` | malformed skipped first; counts of valid selected rows only |
| S112 | Kinds + inverted window (Edge) | valid selected events, `summarize(events, 10, 0, kinds={'login'})` | `{}` |
| S113 | Kinds as list (Assumption) | `kinds=['login']` | same as `{'login'}` |

## 4. Success criteria check

- SC-101..SC-104: covered by scenarios S101–S113 (pytest assertions).
- SC-105 (no perceptible delay with `kinds` for thousands of events): optional sanity check —

```bash
python -c "
import time, random
from app import summarize
events = [(str(i), 'u%d' % (i % 100), 'k%d' % (i % 5), random.randint(0, 60)) for i in range(5000)]
t0 = time.perf_counter(); summarize(events, 0, 60, kinds={'k0','k1'}); print('%.1f ms' % ((time.perf_counter() - t0) * 1000))
"
```

Expected: well under perceptible latency (single-digit to low-double-digit milliseconds on typical hardware).
