"""Pure aggregation helpers for MAX channel reports.

Stats are generated from time-stamped snapshots and published messages.
Without a baseline, figures are reported as unavailable, never invented.
"""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

try:
    from .notifications import format_evening_digest, format_statistics, weekly_window, daily_window
except ImportError:
    from notifications import format_evening_digest, format_statistics, weekly_window, daily_window

MSK = ZoneInfo("Europe/Moscow")

def publication_count(posts, start_ms, end_ms):
    """Count unique published channel messages in a period.

    Supports both raw MAX messages and normalized history records persisted
    in YDB. A calendar draft is never counted as a publication.
    """
    ids = set()
    for post in posts:
        timestamp = post.get("created_at_ms", post.get("timestamp"))
        body = post.get("body") or {}
        message_id = post.get("message_id") or body.get("mid")
        if (
            message_id is not None
            and type(timestamp) is int
            and start_ms <= timestamp < end_ms
        ):
            ids.add(str(message_id))
    return len(ids)

def views_sum(posts):
    total = 0
    counted = 0
    for post in posts:
        stat = post.get("stat") or {}
        value = stat.get("views")
        if isinstance(value, int) and value >= 0:
            total += value
            counted += 1
    return total if counted else None

def calculate_delta(current, baseline, key):
    now = current.get(key) if current else None
    before = baseline.get(key) if baseline else None
    if not isinstance(now, int) or not isinstance(before, int):
        return None
    return now - before

def most_recent_baseline(snapshots, start_ms):
    """Baseline at or before window start; do not use an unrelated later snapshot."""
    eligible = [row for row in snapshots
                if isinstance(row.get("observed_at_ms"), int)
                and row["observed_at_ms"] <= start_ms]
    return max(eligible, key=lambda row: row["observed_at_ms"]) if eligible else None

def make_report(slot, now, posts, current_snapshot, historical_snapshots, calendar):
    local = now.astimezone(MSK)
    if slot == "evening":
        date = local.date().isoformat()
        start, end = daily_window(date)
        period = "за сегодня"
    elif slot == "weekly":
        if local.weekday() != 6:
            raise ValueError("Weekly reports run on Sunday")
        date = local.date().isoformat()
        start, end = weekly_window(date)
        period = "за неделю"
    else:
        raise ValueError("Unknown report slot")
    baseline = most_recent_baseline(historical_snapshots, start)
    count = publication_count(posts, start, min(end, int(now.timestamp()*1000)+1))
    views = calculate_delta(current_snapshot, baseline, "views_total")
    audience = calculate_delta(current_snapshot, baseline, "subscribers_count")
    current_subscribers = current_snapshot.get("subscribers_count")
    if slot == "evening":
        return format_evening_digest(date, count, views, audience, current_subscribers, calendar)
    return format_statistics(period, count, views, audience, current_subscribers)
