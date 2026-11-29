import json
import os
import ssl
import urllib.error
import urllib.request
import urllib.parse

from history import CHANNEL_ID, BOT_ID, CHANNEL_TITLE, merge_posts

BASE = "https://platform-api2.max.ru"

def _get(path):
    token = os.environ.get("MAX_TOKEN", "")
    if not token:
        return {"ok": False, "error": "MAX_TOKEN not configured"}
    request = urllib.request.Request(
        BASE + path,
        headers={"Authorization": token, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(
            request, timeout=12,
            context=ssl.create_default_context(
                cafile=os.path.join(os.path.dirname(__file__), "russian_trusted_root_ca.pem")
            ),
        ) as response:
            return {"ok": True, "status": response.status, "data": json.load(response)}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "status": exc.code, "error": exc.reason}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:160]}

def handler(event, context):
    action = event.get("action", "health") if isinstance(event, dict) else "health"
    # Authenticated HTTP calls supply a request envelope rather than a direct invoke payload.
    if action == "health" and isinstance(event, dict):
        body = event.get("body")
        if isinstance(body, str):
            try:
                request_body = json.loads(body)
                if isinstance(request_body, dict):
                    action = request_body.get("action", "health")
            except (ValueError, TypeError):
                pass
    if action == "health":
        result = _get("/me")
        if result.get("ok"):
            bot = result.pop("data", {})
            result["bot_id"] = bot.get("user_id")
            result["bot_name"] = bot.get("name") or bot.get("first_name")
            result["message"] = "MAX authentication succeeded"
        return result
    if action == "group_check":
        group_id = -81819120849473
        check = _get("/chats/" + str(group_id))
        if not check.get("ok"):
            return check
        info = check.get("data") or {}
        return {
            "ok": True, "status": 200,
            "group_id": group_id,
            "group_type": info.get("type"),
            "group_title": info.get("title"),
            "read_only": True,
        }
    if action == "channel_preview":
        auth = _get("/me")
        if not auth.get("ok"):
            return auth
        if (auth.get("data") or {}).get("user_id") != BOT_ID:
            return {"ok": False, "error": "Unexpected bot identity"}
        chat = _get("/chats/" + str(CHANNEL_ID))
        if not chat.get("ok"):
            return chat
        info = chat.get("data") or {}
        if info.get("type") != "channel" or info.get("title") != CHANNEL_TITLE:
            return {"ok": False, "error": "Unexpected channel identity"}
        params = urllib.parse.urlencode({"chat_id": CHANNEL_ID, "count": 20})
        result = _get("/messages?" + params)
        if not result.get("ok"):
            return result
        messages = (result.get("data") or {}).get("messages") or []
        posts = merge_posts([messages])
        return {
            "ok": True,
            "status": 200,
            "channel_id": CHANNEL_ID,
            "channel_title": CHANNEL_TITLE,
            "posts_count": len(posts),
            "posts": [
                {"message_id": p["message_id"], "created_at_ms": p["created_at_ms"],
                 "text_preview": p["text"][:160]}
                for p in posts
            ],
            "read_only": True,
        }
    if action == "updates":
        result = _get("/updates?limit=30&timeout=0")
        if result.get("ok"):
            data = result.pop("data", {})
            events = data.get("updates", []) if isinstance(data, dict) else []
            result["events"] = [
                {"type": x.get("update_type"),
                 "chat_id": x.get("chat_id") or (x.get("message") or {}).get("recipient", {}).get("chat_id")}
                for x in events if isinstance(x, dict)
            ]
            result["events_count"] = len(events)
        return result
    return {"ok": False, "error": "Unknown action"}
