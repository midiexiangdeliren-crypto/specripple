def first_slot(window: tuple[int, int], busy: list[tuple[int, int]],
               duration: int) -> int | None:
    start, end = window
    if start > end or duration <= 0:
        raise ValueError("invalid window or duration")
    if busy:
        start = max(start, busy[-1][1])
    return start if start + duration <= end else None
