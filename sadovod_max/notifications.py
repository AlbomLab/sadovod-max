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

def format_today_notice(day, rows):
    posts = [x for x in rows if x.get("date") == day and x.get("status") not in ("cancelled", "published")]
    title = f"Доброе утро! План канала на {day}:"
    if not posts:
        return title + "\nПубликаций на сегодня не запланировано."
    lines = [title]
    for row in sorted(posts, key=lambda x: (x.get("time", "12:00"), x.get("number", 0))):
        lines.append(f"• {row.get('time', 'время не указано')} — {row.get('topic', 'Без названия')} ({row.get('status', 'не проверено')})")
    return "\n".join(lines)

def format_statistics(label, posts_count, views_delta, subscribers_delta, subscribers_now):
    lines = [f"Садовод на Короткой — статистика {label}",
             f"Новых публикаций: {posts_count}"]
    lines.append("Прирост просмотров: " + (str(views_delta) if views_delta is not None else "недоступен (нет предыдущего снимка)"))
    lines.append("Изменение подписчиков: " + (f"{subscribers_delta:+d}" if subscribers_delta is not None else "недоступно (нет предыдущего снимка)"))
    lines.append("Подписчиков сейчас: " + (str(subscribers_now) if subscribers_now is not None else "нет данных"))
    return "\n".join(lines)

def should_run(slot, current):
    """Schedule checks on Moscow local wall clock time."""
    local = current.astimezone(TZ)
    if slot == "morning":
        return local.hour == 6 and local.minute == 0
    if slot == "evening":
        return local.hour == 18 and local.minute == 0
    if slot == "weekly":
        return local.weekday() == 6 and local.hour == 8 and local.minute == 0
    return False
