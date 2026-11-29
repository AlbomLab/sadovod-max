"""Pure helpers for channel history and editorial calendar (no network or writes)."""
from datetime import datetime, timezone

CHANNEL_ID = -80754917069377
BOT_ID = 570919888
CHANNEL_TITLE = "Садовод на Короткой"

def normalize_post(message):
    body = message.get("body") or {}
    mid = body.get("mid")
    timestamp = message.get("timestamp")
    if not mid or not isinstance(timestamp, int) or timestamp <= 0:
        return None
    return {
        "message_id": str(mid),
        "created_at_ms": timestamp,
        "text": body.get("text") or "",
        "raw": message,
    }

def merge_posts(pages):
    by_id = {}
    for page in pages:
        for item in page:
            post = normalize_post(item)
            if post is not None:
                by_id[post["message_id"]] = post
    return sorted(by_id.values(), key=lambda x: (x["created_at_ms"], x["message_id"]))

def next_page_before(batch, prior=None):
    stamps = [m.get("timestamp") for m in batch if isinstance(m.get("timestamp"), int)]
    if not stamps:
        raise ValueError("MAX response lacks message timestamps")
    bound = min(stamps) - 1
    if prior is not None and bound >= prior:
        raise ValueError("MAX pagination did not advance")
    return bound

def schedule_rows(plan):
    if plan.get("channel_id") != CHANNEL_ID:
        raise ValueError("Wrong channel in calendar")
    seen = set()
    result = []
    for item in plan.get("items", []):
        number = item["number"]
        if not isinstance(number, int) or number <= 0 or number in seen:
            raise ValueError("Invalid or duplicated calendar number")
        seen.add(number)
        date = item["date"]
        datetime.strptime(date, "%Y-%m-%d")
        result.append({
            "number": number,
            "date": date,
            "topic": item["topic"],
            "status": item.get("status", "unverified"),
            "max_message_id": item.get("max_message_id"),
        })
    return sorted(result, key=lambda x: x["number"])
