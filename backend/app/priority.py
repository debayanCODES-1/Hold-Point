CHECK_PRIORITY = {"equipment": 100, "delivery": 70, "ship_out": 45, "whereabouts": 10}


def priority(check_type: str) -> int:
    return CHECK_PRIORITY[check_type]
