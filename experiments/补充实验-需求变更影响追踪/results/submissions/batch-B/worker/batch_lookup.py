BATCH_LIMIT = 75


def validate_lookup(items):
    if len(items) > BATCH_LIMIT:
        raise ValueError('batch limit exceeded')
    return len(items)
