def merge_settings(defaults: dict, override: dict) -> dict:
    """Merge ``override`` on top of ``defaults`` recursively.

    - Nested dicts (present on both sides) are merged recursively.
    - ``None`` in the override deletes the key where a dictionary merge is
      taking place (including the top level).
    - If the default value is not a dict but the override supplies a dict,
      the override dict is taken literally (None stays ordinary data).
    - Lists and scalars replace whole values.
    - Inputs are never mutated; output mutable objects are independent.
    """
    result = {}
    for key, default_value in defaults.items():
        if key not in override:
            result[key] = _copy(default_value)
        else:
            merged = _merge_value(default_value, override[key])
            if merged is _DELETED:
                pass  # key dropped by explicit None in override
            else:
                result[key] = merged
    for key, override_value in override.items():
        if key not in defaults:
            result[key] = _copy(override_value)
    return result


class _Deleted:
    """Sentinel marking a key that must be removed."""


_DELETED = _Deleted()


def _merge_value(default_value, override_value):
    # Delete semantics only apply where a dictionary merge is taking place:
    # both sides must be dicts (or the override deletes a key that exists).
    if override_value is None:
        # We are only called within dictionary-merge contexts, so an
        # explicit None in the override deletes the key.
        return _DELETED
    if isinstance(default_value, dict) and isinstance(override_value, dict):
        merged = {}
        for key, dv in default_value.items():
            if key not in override_value:
                merged[key] = _copy(dv)
            else:
                m = _merge_value(dv, override_value[key])
                if m is not _DELETED:
                    merged[key] = m
        for key, ov in override_value.items():
            if key not in default_value:
                merged[key] = _copy(ov)
        return merged
    # Replacement (lists, scalars, literal dicts): take override as-is.
    return _copy(override_value)


def _copy(value):
    if isinstance(value, dict):
        return {k: _copy(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_copy(v) for v in value]
    return value
