AUTO_EXPORT_DAYS = 14


def expires_on(created_day, automatic=True):
    return created_day + AUTO_EXPORT_DAYS if automatic else None
