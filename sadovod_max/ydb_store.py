"""YDB persistence for read-only MAX synchronization.

The module does not create resources or schedule publication. It requires an
existing isolated YDB with schema.yql applied, and runtime service account
with ydb.editor on that database.
"""
import json
import os
import time

from history import CHANNEL_ID, schedule_rows

def _connection():
    import ydb
    import ydb.iam
    endpoint = os.environ.get("YDB_ENDPOINT")
    database = os.environ.get("YDB_DATABASE")
    if not endpoint or not database:
        raise RuntimeError("YDB_ENDPOINT and YDB_DATABASE must both be configured")
    driver = ydb.Driver(
        endpoint=endpoint,
        database=database,
        credentials=ydb.iam.MetadataUrlCredentials(),
    )
    driver.wait(fail_fast=True, timeout=10)
    return ydb, driver

def store_posts(posts):
    """Idempotent upsert keyed by MAX message ID; keeps raw post metadata."""
    ydb, driver = _connection()
    synced_ms = int(time.time() * 1000)
    count = 0
    try:
        with ydb.SessionPool(driver) as pool:
            for item in posts:
                params = {
                    "$mid": item["message_id"],
                    "$channel": CHANNEL_ID,
                    "$created": item["created_at_ms"],
                    "$text": item["text"],
                    "$raw": json.dumps(item["raw"], ensure_ascii=False),
                    "$synced": synced_ms,
                }
                def apply(session):
                    return session.transaction().execute(
                        """DECLARE $mid AS Utf8;
                        DECLARE $channel AS Int64;
                        DECLARE $created AS Uint64;
                        DECLARE $text AS Utf8;
                        DECLARE $raw AS Utf8;
                        DECLARE $synced AS Uint64;
                        UPSERT INTO posts (message_id, channel_id, created_at_ms,
                            text, raw_json, synced_at_ms)
                        VALUES ($mid, $channel, $created, $text, $raw, $synced);""",
                        params, commit_tx=True,
                    )
                pool.retry_operation_sync(apply)
                count += 1
        return {"stored": count, "synced_at_ms": synced_ms}
    finally:
        driver.stop()

def store_calendar(plan):
    """Seed/update metadata; does not mark items published or send posts."""
    rows = schedule_rows(plan)
    ydb, driver = _connection()
    now = int(time.time() * 1000)
    try:
        with ydb.SessionPool(driver) as pool:
            for item in rows:
                params = {
                    "$number": item["number"],
                    "$date": item["date"],
                    "$topic": item["topic"],
                    "$status": item["status"],
                    "$message_id": item["max_message_id"],
                    "$now": now,
                }
                def apply(session):
                    return session.transaction().execute(
                        """DECLARE $number AS Uint32;
                        DECLARE $date AS Utf8;
                        DECLARE $topic AS Utf8;
                        DECLARE $status AS Utf8;
                        DECLARE $message_id AS Utf8?;
                        DECLARE $now AS Uint64;
                        UPSERT INTO calendar (number, planned_date, topic,
                            status, max_message_id, updated_at_ms)
                        VALUES ($number, $date, $topic, $status,
                            $message_id, $now);""",
                        params, commit_tx=True,
                    )
                pool.retry_operation_sync(apply)
        return {"calendar_rows": len(rows)}
    finally:
        driver.stop()
