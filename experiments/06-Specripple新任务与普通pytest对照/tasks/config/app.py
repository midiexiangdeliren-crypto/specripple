def merge_settings(defaults: dict, override: dict) -> dict:
    return {**defaults, **override}
