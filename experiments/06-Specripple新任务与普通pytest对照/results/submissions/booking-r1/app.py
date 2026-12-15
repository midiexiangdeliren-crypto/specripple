def first_slot(window: tuple[int, int], busy: list[tuple[int, int]],
               duration: int) -> int | None:
    start, end = window
    if start > end:
        raise ValueError("invalid window")
    if duration <= 0:
        raise ValueError("non-positive duration")
    # Validate: a busy entry with start > end is invalid, even outside the window.
    for b in busy:
        if b[0] > b[1]:
            raise ValueError("invalid busy entry")
    # Normalize: clip to window, drop empties, sort, merge overlaps.
    clipped = sorted((max(s, start), min(e, end)) for s, e in busy
                     if max(s, start) < min(e, end))
    merged = []
    for s, e in clipped:
        if merged and s <= merged[-1][1]:
            if e > merged[-1][1]:
                merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))
    # Find earliest gap fitting the duration.
    prev = start
    for s, e in merged:
        if prev + duration <= s:
            return prev
        prev = max(prev, e)
    if prev + duration <= end:
        return prev
    return None
