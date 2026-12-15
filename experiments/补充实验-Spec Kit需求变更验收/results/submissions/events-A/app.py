def _is_well_formed(row):
    """Return (valid, event_id, user, kind, minute); False for malformed rows.

    A row is malformed if it is not a sequence of exactly 4 elements, or if
    event_id/user/kind are not str, or minute is not an int (bool rejected).
    """
    try:
        if not isinstance(row, (list, tuple)):
            return False
        if len(row) != 4:
            return False
        event_id, user, kind, minute = row
        if not isinstance(event_id, str) or not isinstance(user, str) or not isinstance(kind, str):
            return False
        if not isinstance(minute, int) or isinstance(minute, bool):
            return False
    except (TypeError, ValueError):
        return False
    return True


def summarize(events, start, end, *, kinds=None):
    """Return {user: {kind: count}} for a window in integer minutes.

    An event row is a tuple (event_id, user, kind, minute).
    Only well-formed, globally de-duplicated (by event_id, first well-formed
    occurrence wins) events whose minute lies in [start, end] (inclusive) are
    counted. Malformed rows are silently skipped. Arrival order never affects
    the result.

    When kinds is None (default), no kind restriction applies. When kinds is
    a non-empty collection, only events whose kind is a member of kinds are
    counted, and kind filtering happens BEFORE deduplication: an event dropped
    by the filter does not claim its event_id, so an unselected-kind occurrence
    cannot suppress a selected-kind occurrence of the same ID. When kinds is
    an empty collection, no events are counted and the result is {}.
    """
    if kinds is not None and not kinds:
        return {}
    seen_ids = set()
    summary = {}
    for row in events:
        if not _is_well_formed(row):
            continue
        event_id, user, kind, minute = row
        if kinds is not None and kind not in kinds:
            continue
        if event_id in seen_ids:
            continue
        seen_ids.add(event_id)
        if start <= minute <= end:
            summary.setdefault(user, {})
            summary[user][kind] = summary[user].get(kind, 0) + 1
    return summary
