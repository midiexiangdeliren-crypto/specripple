def retry_delay(attempt: int, initial: int, maximum: int,
                retry_after: int | None = None) -> int:
    if attempt < 1 or initial < 0 or maximum < 0:
        raise ValueError("invalid retry settings")
    if retry_after is not None and retry_after < 0:
        raise ValueError("invalid retry settings")

    # Exponential backoff: initial doubled per attempt after the first,
    # saturating at maximum before building huge intermediate powers.
    delay = initial
    for _ in range(attempt - 1):
        if delay >= maximum:
            delay = maximum
            break
        delay *= 2
    delay = min(delay, maximum)

    if retry_after is not None:
        delay = max(delay, retry_after)
        delay = min(delay, maximum)

    return delay
