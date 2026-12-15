def _is_well_formed(row):
    """Return (ok, event_id, user, kind, minute) for a raw event row.

    A row is malformed if it is not a sequence of exactly 4 elements, or if
    event_id/user/kind are not str, or minute is not an int (bool rejected).
    """
    if not isinstance(row, (tuple, list)) or len(row) != 4:
        return (False, None, None, None, None)
    event_id, user, kind, minute = row
    if not isinstance(event_id, str) or not isinstance(user, str) \
            or not isinstance(kind, str):
        return (False, None, None, None, None)
    if not isinstance(minute, int) or isinstance(minute, bool):
        return (False, None, None, None, None)
    return (True, event_id, user, kind, minute)


def summarize(events, start, end):
    """Return {user: {kind: count}} for a window in integer minutes.

    An event row is a tuple (event_id, user, kind, minute).
    """
    summary = {}
    seen_ids = set()
    for row in events:
        ok, event_id, user, kind, minute = _is_well_formed(row)
        if not ok:
            continue  # malformed: silently skipped (FR-006, FR-007)
        if event_id in seen_ids:
            continue  # duplicate ID: first well-formed occurrence wins (FR-003, FR-004)
        seen_ids.add(event_id)
        if not (start <= minute <= end):  # inclusive window (FR-001)
            continue
        summary.setdefault(user, {})
        summary[user][kind] = summary[user].get(kind, 0) + 1  # FR-002
    return summary
