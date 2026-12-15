def first_slot(window: tuple[int, int], busy: list[tuple[int, int]],
               duration: int) -> int | None:
    start, end = window
    if start > end or duration <= 0:
        raise ValueError("invalid window or duration")
    for s, e in busy:
        if s > e:
            raise ValueError("invalid busy entry")
    candidate = start
    for s, e in sorted(busy):
        if e <= candidate or e == s:
            continue
        if s >= candidate + duration:
            break
        candidate = e
    if candidate + duration <= end:
        return candidate
    return None
