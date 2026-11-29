#!/usr/bin/env python3
"""Read-only MAX channel history export. No publishing and no repo writes."""
import datetime as dt
import json
import os
from pathlib import Path
import ssl
import subprocess
import urllib.error
import urllib.parse
import urllib.request

CHANNEL_ID = -80754917069377
SECRET_ID = "e6q06ekb0omoi4ijv6oi"
BASE = "https://platform-api2.max.ru"
ROOT = Path(__file__).resolve().parent.parent
CERT = ROOT / "russian_trusted_root_ca.pem"
OUT = ROOT / "data" / "private"

def token_from_lockbox():
    raw = subprocess.check_output([
        "yc", "lockbox", "payload", "get", SECRET_ID, "--format", "json"
    ], text=True)
    entries = json.loads(raw)["entries"]
    return next(e["text_value"] for e in entries if e["key"] == "token")

def api_get(token, path, params=None):
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "Authorization": token, "Accept": "application/json"
    })
    context = ssl.create_default_context(cafile=str(CERT))
    with urllib.request.urlopen(req, context=context, timeout=25) as res:
        return json.load(res)

def main():
    if not CERT.is_file():
        raise SystemExit("Missing verified Russian root certificate in project directory")
    token = token_from_lockbox()
    bot = api_get(token, "/me")
    if bot.get("user_id") != 570919888:
        raise SystemExit("Wrong MAX bot. Refusing to sync.")
    chat = api_get(token, f"/chats/{CHANNEL_ID}")
    if chat.get("type") != "channel" or chat.get("title") != "Садовод на Короткой":
        raise SystemExit("Channel identity mismatch. Refusing to sync.")
    messages = {}
    upper = None
    pages = 0
    while pages < 200:
        params = {"chat_id": CHANNEL_ID, "count": 100}
        if upper is not None:
            params["from"] = upper
        batch = api_get(token, "/messages", params).get("messages", [])
        if not batch:
            break
        for item in batch:
            body = item.get("body") or {}
            mid = body.get("mid")
            if mid:
                messages[str(mid)] = item
        times = [m.get("timestamp") for m in batch if isinstance(m.get("timestamp"), int)]
        if not times:
            raise RuntimeError("No message timestamps available for pagination")
        new_upper = min(times) - 1
        if upper is not None and new_upper >= upper:
            raise RuntimeError("Pagination did not advance")
        upper = new_upper
        pages += 1
        if len(batch) < 100:
            break
    else:
        raise RuntimeError("Reached page limit; export may be incomplete")

    posts = sorted(messages.values(), key=lambda m: m.get("timestamp", 0))
    export = {
        "channel_id": CHANNEL_ID,
        "channel_title": chat["title"],
        "synced_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "count": len(posts),
        "posts": posts,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    os.chmod(OUT, 0o700)
    target = OUT / "max_channel_archive.json"
    target.write_text(json.dumps(export, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(target, 0o600)
    print("CHANNEL:", chat["title"])
    print("POSTS EXPORTED:", len(posts))
    print("PAGES:", pages)
    print("ARCHIVE:", target)
    print("READ ONLY: YES")
    print("Note: this is a local Cloud Shell snapshot, not yet a YDB backup.")

if __name__ == "__main__":
    main()
