def fit_to_daily_budget(items: list[dict], daily_minutes: int = 60) -> list[dict]:
    """Pack ordered work into day offsets, splitting oversized items without losing minutes."""
    if daily_minutes <= 0:
        raise ValueError("daily minutes must be positive")
    result: list[dict] = []
    used = day = 0
    for item in items:
        remaining = item["minutes"]
        if remaining <= 0:
            raise ValueError("activity minutes must be positive")
        if remaining <= daily_minutes and used + remaining > daily_minutes:
            day, used = day + 1, 0
        while remaining:
            if used == daily_minutes:
                day, used = day + 1, 0
            chunk = min(remaining, daily_minutes - used)
            result.append({**item, "minutes": chunk, "day_offset": day})
            used += chunk
            remaining -= chunk
    return result
