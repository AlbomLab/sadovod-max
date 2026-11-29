import json
import os
import ssl
import urllib.error
import urllib.request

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
    if action == "health":
        result = _get("/me")
        if result.get("ok"):
            bot = result.pop("data", {})
            result["bot_id"] = bot.get("user_id")
            result["bot_name"] = bot.get("name") or bot.get("first_name")
            result["message"] = "MAX authentication succeeded"
        return result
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
