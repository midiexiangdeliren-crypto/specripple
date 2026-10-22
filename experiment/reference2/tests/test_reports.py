from app.reports import rate_snapshot


def test_snapshot_contains_every_tier():
    snapshot = rate_snapshot()
    assert set(snapshot["rates"]) == {"regular", "silver", "gold", "platinum"}
    assert snapshot["rates"]["gold"] == 0.12


def test_snapshot_contains_threshold():
    assert rate_snapshot()["free_shipping_threshold_yuan"] == 199.0
