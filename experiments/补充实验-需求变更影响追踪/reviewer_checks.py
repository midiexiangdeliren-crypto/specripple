import json
from pathlib import Path

import pytest


def test_reminders_behavior():
    from service.reminders import send_at

    assert send_at(590) == 542
    assert send_at(590, 11) == 579
    settings = json.loads(Path("config/rollout_defaults.json").read_text(encoding="utf-8"))
    assert settings == {"appointment_reminder_hours": 48, "cancel_cutoff_hours": 24}


def test_exports_behavior():
    from engine.expiration import expires_on

    assert expires_on(55) == 69
    assert expires_on(55, False) is None
    cleanup = json.loads(Path("ops/schedules/export_cleanup.json").read_text(encoding="utf-8"))
    assert cleanup == {"automatic_export_days": 14, "manual_export_days": None, "runs_at": "02:30"}


def test_batch_behavior():
    from worker.batch_lookup import validate_lookup
    from worker.search import MAX_PAGE_SIZE

    assert validate_lookup(list(range(74))) == 74
    assert validate_lookup(list(range(75))) == 75
    with pytest.raises(ValueError):
        validate_lookup(list(range(76)))
    assert MAX_PAGE_SIZE == 50
    limits = json.loads(Path("gateway/limits.json").read_text(encoding="utf-8"))
    assert limits == {"batch_lookup_max": 75, "single_search_max": 50}
