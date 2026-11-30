"""MAX message transport modeled on AlbomLab Pro / CRM.

Single direct authenticated POST with a negative chat_id for a group.
No public Cloud Function HTTP invocation, no extra bot, no OpenAI API.
Called only by a scheduled server-side job after recipient validation.
"""
import json
import os
import ssl
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://platform-api2.max.ru"
GROUP_ID = -81819120849473

class MAXDeliveryError(Exception):
    pass

def send_max_message(chat_id, text, *, token=None, ca_file=None, timeout=12):
    if not isinstance(chat_id, int) or chat_id >= 0:
        raise ValueError("Only approved negative MAX group chat IDs are supported")
    if chat_id != GROUP_ID:
        raise ValueError("Unexpected MAX chat ID")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Empty notification")
    secret = token if token is not None else os.environ.get("MAX_TOKEN", "")
    if not secret:
        raise MAXDeliveryError("MAX_TOKEN not configured")
    path = "/messages?" + urllib.parse.urlencode({"chat_id": chat_id})
    payload = json.dumps({"text": text}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        BASE_URL + path,
        data=payload,
        headers={"Authorization": secret, "Content-Type": "application/json"},
        method="POST",
    )
    if ca_file is None:
        ca_file = os.path.join(os.path.dirname(__file__), "russian_trusted_root_ca.pem")
    context = ssl.create_default_context(cafile=ca_file)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=context) as res:
            if not 200 <= res.status < 300:
                raise MAXDeliveryError("MAX returned HTTP " + str(res.status))
            return json.load(res)
    except urllib.error.HTTPError as exc:
        raise MAXDeliveryError("MAX returned HTTP " + str(exc.code)) from exc
    except urllib.error.URLError as exc:
        raise MAXDeliveryError("MAX connection failed: " + type(exc.reason).__name__) from exc
