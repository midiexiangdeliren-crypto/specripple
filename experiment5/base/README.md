# pricing

A tiny invoice-pricing library. Amounts are integer minor units (cents, yen, fils).
The library is intentionally small: one module per concern, with the project's tests
under `tests/`.

```bash
python -m pytest -q
```

Modules: `money` (parse/format), `discounts` (rule stacking), `proration`
(partial periods), `importer` (CSV invoices).
