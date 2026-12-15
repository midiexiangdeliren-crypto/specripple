def merge_settings(defaults: dict, override: dict) -> dict:
    """Merge `override` on top of `defaults` recursively.

    Rules (per SPEC.md):
    - Nested dicts merge recursively when both sides have dicts for a key.
    - None in the override deletes the key where a dict merge happens
      (including top level).
    - If defaults has no dict for a key and override supplies a dict, the
      override dict is taken literally (no None-deletion inside it).
    - Lists and scalars replace whole values.
    - None inside a replacement list or literal dict remains ordinary data.
    - Inputs are not mutated; mutable values in the output are independent.
    """

    def deep_merge(base: dict, over: dict) -> dict:
        result = dict(base)
        for key, value in over.items():
            if value is None:
                result.pop(key, None)
            elif isinstance(value, dict) and key in result and isinstance(result[key], dict):
                result[key] = deep_merge(result[key], value)
            elif isinstance(value, dict):
                result[key] = _copy_mutable(value)
            elif isinstance(value, list):
                result[key] = list(value)
            else:
                result[key] = value
        return result

    def _copy_mutable(value):
        if isinstance(value, dict):
            return {k: _copy_mutable(v) for k, v in value.items()}
        if isinstance(value, list):
            return [_copy_mutable(v) for v in value]
        return value

    return deep_merge(dict(defaults), override)
