"""Guarded notification orchestration.

This module deliberately does NOT depend on MAX or YDB clients.
The production adapter must supply durable claim/completion methods;
no outbound notification is permitted without a successful claim.
"""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from .notifications import should_run
from .report_service import make_report

TZ = ZoneInfo("Europe/Moscow")
GROUP_ID = -81819120849473
CHANNEL_ID = -80754917069377

class NotificationNotReady(RuntimeError):
    pass

def delivery_key(slot, now):
    local = now.astimezone(TZ)
    if slot == "evening":
        return "evening:" + local.date().isoformat()
    if slot == "weekly":
        return "weekly:" + local.date().isoformat()
    raise ValueError("Unknown slot")

def run_notification(
    slot, now, posts, current_snapshot, snapshots, calendar,
    *, transport, outbox, enabled=False, destination_chat_id=GROUP_ID,
):
    """Send once only when enabled AND durable outbox has claimed this slot.

    Outbox contract:
      claim(key) -> bool, atomically reserves a delivery slot
      success(key, result) -> None, persists receipt
      failure(key, reason) -> None, persists failure for controlled retry

    If delivery acknowledgement is lost, exactly-once semantics cannot be
    guaranteed by MAX. A production adapter must reconcile uncertain sends
    before retrying them.
    """
    if not enabled:
        return {"ok": True, "status": "disabled", "sent": False}
    if destination_chat_id != GROUP_ID:
        raise NotificationNotReady("Unexpected recipient")
    if not should_run(slot, now):
        return {"ok": True, "status": "not_due", "sent": False}
    if outbox is None or transport is None:
        raise NotificationNotReady("Outbox and transport are required")
    key = delivery_key(slot, now)
    # Build the message before reserving the delivery slot.
    # A formatting failure must not strand an outbox claim.
    text = make_report(slot, now, posts, current_snapshot, snapshots, calendar)
    if not outbox.claim(key):
        return {"ok": True, "status": "already_claimed", "sent": False, "key": key}
    try:
        result = transport(destination_chat_id, text)
    except Exception as exc:
        # Never log or return transport credentials or response payloads.
        outbox.failure(key, type(exc).__name__)
        return {"ok": False, "status": "send_failed", "sent": False, "key": key}
    outbox.success(key, result)
    return {"ok": True, "status": "sent", "sent": True, "key": key}
