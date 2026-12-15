DEFAULT_LEAD_HOURS = 48


def send_at(start_hour, lead_hours=None):
    return start_hour - (DEFAULT_LEAD_HOURS if lead_hours is None else lead_hours)
