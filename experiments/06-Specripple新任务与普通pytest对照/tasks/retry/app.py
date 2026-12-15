def retry_delay(attempt: int, initial: int, maximum: int,
                retry_after: int | None = None) -> int:
    if attempt < 1 or initial < 0 or maximum < 0:
        raise ValueError("invalid retry settings")
    return min(initial * attempt, maximum)
