# orderflow

A small checkout backend for a Chinese storefront. It turns an order subtotal
plus a membership tier into a money breakdown and a plain-text receipt, and it
is used by the order service before payment.

## Layout

- `app/pricing.py` — membership tier discount rates.
- `app/checkout.py` — shipping fee and the money breakdown.
- `app/notify.py` — receipt text sent to the customer.
- `app/reports.py` — monthly rate snapshot for the finance export.
- `legacy/rates_export.py` — legacy rate table the finance export reads.
- `docs/pricing-rules.md` — business rules currently in force.
- `docs/api.md` — module-level API contract.
- `docs/admin-guide.md` — customer-service runbook.

## Business rules in one line each

- Silver members get 5% off, gold members get 12% off, platinum members get 20% off, regular members pay full price.
- Shipping is free once the discounted amount reaches 199 yuan; below that the fee is a flat 8 yuan.

## Tests

```bash
python -m pytest -q
```
