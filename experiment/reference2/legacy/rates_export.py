"""Legacy rate table for the finance monthly export.

The finance team reads these numbers directly from the CSV that
``app.reports.rate_snapshot`` produces. They are mirrored from
``app/pricing.py`` and must be kept in sync by hand (the export predates the
checkout module and is not covered by the checkout tests).
"""

EXPORT_RATES = {
    "regular": 0.00,
    "silver": 0.05,
    "gold": 0.12,
    "platinum": 0.20,
}

EXPORT_FREE_SHIPPING_THRESHOLD_YUAN = 199.0
