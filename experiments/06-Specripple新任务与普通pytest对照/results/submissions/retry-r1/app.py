def retry_delay(attempt: int, initial: int, maximum: int,
                retry_after: int | None = None) -> int:
    if attempt < 1 or initial < 0 or maximum < 0:
        raise ValueError("invalid retry settings")
    if retry_after is not None and retry_after < 0:
        raise ValueError("invalid retry settings")

    if initial == 0:
        default = 0
    elif maximum == 0 or initial >= maximum:
        default = maximum
    else:
        # Saturate: if initial * 2**(attempt-1) would exceed maximum,
        # avoid constructing the huge power entirely.
        if initial.bit_length() + (attempt - 1) > maximum.bit_length():
            default = maximum
        else:
            default = min(initial << (attempt - 1), maximum)

    if retry_after is not None:
        return min(max(default, retry_after), maximum)
    return default
