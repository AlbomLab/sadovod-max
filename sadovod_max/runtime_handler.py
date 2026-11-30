import json
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import ydb
import ydb.iam

BASE = "https://platform-api2.max.ru"
BOT_ID = 570919888
CHANNEL_ID = -80754917069377
CHANNEL_TITLE = "Садовод на Короткой"
GROUP_ID = -81819120849473
TZ = ZoneInfo("Europe/Moscow")
CA_FILE = os.path.join(os.path.dirname(__file__), "russian_trusted_root_ca.pem")


def _token():
    value = os.environ.get("MAX_TOKEN", "")
    if not value:
        raise RuntimeError("MAX_TOKEN not configured")
    return value


def _request(method, path, payload=None):
    headers = {"Authorization": _token(), "Accept": "application/json"}
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(
        req, timeout=20, context=ssl.create_default_context(cafile=CA_FILE)
    ) as response:
        return json.load(response)


def _get(path):
    return _request("GET", path)


def _driver():
    endpoint = os.environ["YDB_ENDPOINT"]
    database = os.environ["YDB_DATABASE"]
    driver = ydb.Driver(
        endpoint=endpoint,
        database=database,
        credentials=ydb.iam.MetadataUrlCredentials(),
    )
    driver.wait(fail_fast=True, timeout=10)
    return driver


def _fetch_channel(limit=100):
    bot = _get("/me")
    if bot.get("user_id") != BOT_ID:
        raise RuntimeError("Unexpected MAX bot identity")
    chat = _get("/chats/" + str(CHANNEL_ID))
    if chat.get("type") != "channel" or chat.get("title") != CHANNEL_TITLE:
        raise RuntimeError("Unexpected MAX channel identity")
    query = urllib.parse.urlencode({"chat_id": CHANNEL_ID, "count": limit})
    messages = (_get("/messages?" + query) or {}).get("messages") or []
    posts = {}
    for message in messages:
        body = message.get("body") or {}
        mid = body.get("mid")
        stamp = message.get("timestamp")
        if mid and isinstance(stamp, int) and stamp > 0:
            posts[str(mid)] = {
                "message_id": str(mid),
                "created_at_ms": stamp,
                "text": body.get("text") or "",
                "raw": message,
            }
    return chat, sorted(posts.values(), key=lambda x: x["created_at_ms"])


def _sync():
    chat, posts = _fetch_channel()
    observed = int(time.time() * 1000)
    views_values = []
    for post in posts:
        views = (post["raw"].get("stat") or {}).get("views")
        if isinstance(views, int) and views >= 0:
            views_values.append(views)
    subscribers = chat.get("participants_count")
    subscribers = subscribers if isinstance(subscribers, int) and subscribers >= 0 else None
    driver = _driver()
    try:
        with ydb.SessionPool(driver) as pool:
            for post in posts:
                params = {
                    "$mid": post["message_id"], "$channel": CHANNEL_ID,
                    "$created": post["created_at_ms"], "$text": post["text"],
                    "$raw": json.dumps(post["raw"], ensure_ascii=False),
                    "$synced": observed,
                }
                def store(session):
                    return session.transaction().execute(
                        """DECLARE $mid AS Utf8; DECLARE $channel AS Int64;
                        DECLARE $created AS Uint64; DECLARE $text AS Utf8;
                        DECLARE $raw AS Utf8; DECLARE $synced AS Uint64;
                        UPSERT INTO posts (message_id, channel_id, created_at_ms,
                        text, raw_json, synced_at_ms)
                        VALUES ($mid,$channel,$created,$text,$raw,$synced);""",
                        params, commit_tx=True)
                pool.retry_operation_sync(store)
            snapshot = {
                "$at": observed, "$channel": CHANNEL_ID,
                "$subs": subscribers, "$views": sum(views_values) if views_values else None,
                "$posts": len(posts),
            }
            def store_snapshot(session):
                return session.transaction().execute(
                    """DECLARE $at AS Uint64; DECLARE $channel AS Int64;
                    DECLARE $subs AS Int32?; DECLARE $views AS Uint64?;
                    DECLARE $posts AS Uint32;
                    UPSERT INTO statistics_snapshots
                    (observed_at_ms,channel_id,subscribers_count,views_total,posts_count)
                    VALUES ($at,$channel,$subs,$views,$posts);""",
                    snapshot, commit_tx=True)
            pool.retry_operation_sync(store_snapshot)
    finally:
        driver.stop()
    return {
        "ok": True, "stored_posts": len(posts), "observed_at_ms": observed,
        "subscribers_count": subscribers,
        "views_total": sum(views_values) if views_values else None,
    }


def _read_data():
    driver = _driver()
    try:
        with ydb.SessionPool(driver) as pool:
            def read(session):
                return session.transaction(ydb.SerializableReadWrite()).execute(
                    """SELECT message_id,created_at_ms,raw_json FROM posts;
                    SELECT observed_at_ms,subscribers_count,views_total,posts_count
                    FROM statistics_snapshots ORDER BY observed_at_ms;
                    SELECT number,planned_date,topic,status,max_message_id
                    FROM calendar ORDER BY number;""",
                    commit_tx=True)
            sets = pool.retry_operation_sync(read)
        posts = []
        for row in sets[0].rows:
            raw = json.loads(row.raw_json or "{}")
            posts.append({"message_id": row.message_id,
                          "created_at_ms": row.created_at_ms,
                          "stat": raw.get("stat") or {}})
        snapshots = [dict(row) for row in sets[1].rows]
        calendar = [{"number": row.number, "date": row.planned_date,
                     "topic": row.topic, "status": row.status,
                     "max_message_id": row.max_message_id}
                    for row in sets[2].rows]
        return posts, snapshots, calendar
    finally:
        driver.stop()


def _window(slot, now):
    local = now.astimezone(TZ)
    day = local.date()
    if slot == "evening":
        start = datetime.combine(day, datetime.min.time(), TZ)
        end = now
    elif slot == "weekly":
        start_day = day.fromordinal(day.toordinal() - 6)
        start = datetime.combine(start_day, datetime.min.time(), TZ)
        end = now
    else:
        raise ValueError("Unknown slot")
    return int(start.timestamp() * 1000), int(end.timestamp() * 1000)


def _format_report(slot, now, posts, snapshots, calendar):
    start, end = _window(slot, now)
    baseline_rows = [x for x in snapshots if x["observed_at_ms"] <= start]
    baseline = max(baseline_rows, key=lambda x: x["observed_at_ms"]) if baseline_rows else None
    current = snapshots[-1] if snapshots else None
    unique_posts = {p["message_id"] for p in posts if start <= p["created_at_ms"] <= end}
    def delta(key):
        if not current or not baseline:
            return None
        a, b = current.get(key), baseline.get(key)
        return a - b if isinstance(a, int) and isinstance(b, int) else None
    views_delta = delta("views_total")
    subs_delta = delta("subscribers_count")
    subs_now = current.get("subscribers_count") if current else None
    label = "итоги дня" if slot == "evening" else "итоги недели"
    lines = [f"Садовод на Короткой — {label}",
             f"Опубликовано постов: {len(unique_posts)}",
             "Прирост просмотров: " + (f"{views_delta:+d}" if views_delta is not None else "Нет данных для сравнения"),
             "Изменение подписчиков: " + (f"{subs_delta:+d}" if subs_delta is not None else "Нет данных для сравнения"),
             "Всего подписчиков: " + (str(subs_now) if subs_now is not None else "нет данных")]
    if slot == "evening":
        tomorrow = day.fromordinal(day.toordinal() + 1).isoformat()
        rows = [r for r in calendar if r.get("date") == tomorrow and r.get("status") not in ("cancelled","published")]
        lines += ["", "План на завтра"]
        if not rows:
            lines.append("На завтра публикаций не запланировано.")
        else:
            for row in rows:
                lines.append(f"Тема: {row.get('topic') or 'Без названия'}")
                lines.append(f"Статус: {row.get('status') or 'не подтверждено'}")
    return "\n".join(lines)


def _claim(key):
    driver = _driver()
    try:
        with ydb.SessionPool(driver) as pool:
            def operation(session):
                tx = session.transaction(ydb.SerializableReadWrite())
                result = tx.execute(
                    "DECLARE $key AS Utf8; SELECT delivery_key FROM notification_log WHERE delivery_key=$key;",
                    {"$key": key}, commit_tx=False)
                if result[0].rows:
                    tx.rollback()
                    return False
                tx.execute(
                    """DECLARE $key AS Utf8; DECLARE $recipient AS Int64;
                    DECLARE $at AS Uint64; UPSERT INTO notification_log
                    (delivery_key,recipient_user_id,delivered_at_ms,status)
                    VALUES ($key,$recipient,$at,'reserved');""",
                    {"$key": key, "$recipient": GROUP_ID, "$at": int(time.time()*1000)},
                    commit_tx=True)
                return True
            return pool.retry_operation_sync(operation)
    finally:
        driver.stop()


def _complete(key, status, message_id=None):
    driver = _driver()
    try:
        with ydb.SessionPool(driver) as pool:
            def operation(session):
                return session.transaction().execute(
                    """DECLARE $key AS Utf8; DECLARE $status AS Utf8;
                    DECLARE $mid AS Utf8?; DECLARE $at AS Uint64;
                    UPDATE notification_log SET status=$status,max_message_id=$mid,
                    delivered_at_ms=$at WHERE delivery_key=$key;""",
                    {"$key": key, "$status": status, "$mid": message_id,
                     "$at": int(time.time()*1000)}, commit_tx=True)
            pool.retry_operation_sync(operation)
    finally:
        driver.stop()


def _send_report(slot, force=False):
    if os.environ.get("ENABLE_NOTIFICATIONS", "false").lower() != "true" and not force:
        return {"ok": True, "status": "disabled", "sent": False}
    now = datetime.now(timezone.utc)
    local = now.astimezone(TZ)
    due = (slot == "evening" and local.hour == 18 and local.minute < 10) or (
        slot == "weekly" and local.weekday() == 6 and local.hour == 8 and local.minute < 10)
    if not force and not due:
        return {"ok": True, "status": "not_due", "sent": False}
    _sync()
    posts, snapshots, calendar = _read_data()
    key = ("test:" + str(int(time.time()))) if force else f"{slot}:{local.date().isoformat()}"
    text = _format_report(slot, now, posts, snapshots, calendar)
    if not _claim(key):
        return {"ok": True, "status": "already_claimed", "sent": False, "key": key}
    try:
        result = _request("POST", "/messages?" + urllib.parse.urlencode({"chat_id": GROUP_ID}), {"text": text})
        message = result.get("message") if isinstance(result, dict) else None
        mid = ((message or {}).get("body") or {}).get("mid")
        _complete(key, "sent", str(mid) if mid else None)
        return {"ok": True, "status": "sent", "sent": True, "key": key, "message_id": mid}
    except Exception as exc:
        _complete(key, "error")
        return {"ok": False, "status": "send_failed", "error": type(exc).__name__, "key": key}


def handler(event, context):
    action = event.get("action", "health") if isinstance(event, dict) else "health"
    if action == "health":
        bot = _get("/me")
        return {"ok": bot.get("user_id") == BOT_ID, "bot_id": bot.get("user_id")}
    if action == "group_check":
        chat = _get("/chats/" + str(GROUP_ID))
        return {"ok": chat.get("type") in ("chat","group"), "group_id": GROUP_ID,
                "group_type": chat.get("type"), "group_title": chat.get("title")}
    if action == "channel_preview":
        chat, posts = _fetch_channel(20)
        return {"ok": True, "channel_id": CHANNEL_ID, "channel_title": chat.get("title"),
                "posts_count": len(posts)}
    if action == "sync":
        return _sync()
    if action == "evening":
        return _send_report("evening")
    if action == "weekly":
        return _send_report("weekly")
    if action == "test_evening":
        return _send_report("evening", force=True)
    if action == "test_weekly":
        return _send_report("weekly", force=True)
    return {"ok": False, "error": "Unknown action"}
