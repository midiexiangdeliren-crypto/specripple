# Retry scheduling

The callers of `retry_delay(attempt, initial, maximum, retry_after=None)` use attempt 1 for the first retry. Return an integer delay in seconds. Attempt must be at least 1 and the other inputs must be non-negative. Raise ValueError for invalid inputs.

The default delay is initial doubled for every attempt after the first, capped at maximum. If retry_after is supplied it is a server-imposed minimum: take the larger of the default and retry_after, then cap the final result at maximum. Saturate before constructing large intermediate powers, including attempts with a million or more bits. Preserve the signature.
