"""Pure scheduling and statistics helpers for MAX channel, timezone Europe/Moscow.

No network calls, secrets, or posting in this module.
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Moscow")

def local_date(timestamp_ms):
    return datetime.fromtimestamp(timestamp_ms / 1000, timezone.utc).astimezone(TZ).date().isoformat()

def daily_window(day):
    start = datetime.fromisoformat(day).replace(tzinfo=TZ)
    stop = start + timedelta(days=1)
    return int(start.timestamp() * 1000), int(stop.timestamp() * 1000)

def weekly_window(sunday):
    # Sunday 08:00 report: previous Monday 00:00 through Sunday 08:00.
    date = datetime.fromisoformat(sunday).replace(tzinfo=TZ)
    if date.weekday() != 6:
        raise ValueError('Weekly reporting date must be Sunday')
    start = date - timedelta(days=6)
    end = date.replace(hour=8)
    return int(start.timestamp() * 1000), int(end.timestamp() * 1000)

def post_views(message):
    stat = message.get("stat") or {}
    value = stat.get("views")
    return value if isinstance(value, int) and value >= 0 else None

def audience_count(chat):
    count = chat.get("participants_count")
    return count if isinstance(count, int) and count >= 0 else None

def delta(now, before):
    if not isinstance(now, int) or not isinstance(before, int):
        return None
    return now - before

def format_tomorrow_notice(today, rows):
    """Preview tomorrow's calendar; status remains explicit until confirmed."""
    tomorrow = (datetime.fromisoformat(today).date() + timedelta(days=1)).isoformat()
    posts = [x for x in rows if x.get("date") == tomorrow and x.get("status") not in ("cancelled", "published")]
    if not posts:
        return f"План на завтра ({tomorrow}): публикаций не запланировано."
    lines = [f"План на завтра ({tomorrow}):"]
    for row in sorted(posts, key=lambda x: (x.get("time") or "99:99", x.get("number", 0))):
        when = (row.get("time") or "время не указано")
        lines.append(f"• {when} — {row.get('topic', 'Без названия')} (статус: {row.get('status', 'не подтверждён')})")
    return "\n".join(lines)

def format_evening_digest(today, posts_count, views_delta, subscribers_delta, subscribers_now, rows):
    return format_statistics("за день", posts_count, views_delta, subscribers_delta, subscribers_now) + "\n\n" + format_tomorrow_notice(today, rows)

def format_statistics(label, posts_count, views_delta, subscribers_delta, subscribers_now):
    lines = [f"Садовод на Короткой — статистика {label}",
             f"Новых публикаций: {posts_count}"]
    lines.append("Прирост просмотров: " + (str(views_delta) if views_delta is not None else "недоступен (нет предыдущего снимка)"))
    lines.append("Изменение подписчиков: " + (f"{subscribers_delta:+d}" if subscribers_delta is not None else "недоступно (нет предыдущего снимка)"))
    lines.append("Подписчиков сейчас: " + (str(subscribers_now) if subscribers_now is not None else "нет данных"))
    return "\n".join(lines)

def should_run(slot, current):
    """Allow a short delay for Cloud trigger delivery and retries.

    The durable delivery key prevents repeat sends within the window.
    """
    local = current.astimezone(TZ)
    minutes = local.hour * 60 + local.minute
    if slot == "evening":
        return 18 * 60 <= minutes < 18 * 60 + 10
    if slot == "weekly":
        return local.weekday() == 6 and 8 * 60 <= minutes < 8 * 60 + 10
    return False
