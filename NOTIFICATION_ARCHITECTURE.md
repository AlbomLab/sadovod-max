# Adopt the proven AlbomLab notification architecture

## Evidence in existing projects
- Pro: `AlbomLab/albomlab-pro-server/src/app/cloud_handler.py`, functions `_send_max` and `_notify`: direct MAX HTTP POST, negative chat_id for group, event_key deduplication in YDB.
- CRM: `AlbomLab/albomlab-crm/src/function/main.py`, functions `send_direct_msg`, `_notification_outbox`: direct messenger delivery and deferred outbox processing.
- Pro architecture: Yandex Cloud timer triggers and YDB; no need for GitHub to invoke a public diagnostic endpoint after deployment.

## Sadovod implementation target
- Private group chat ID: `-81819120849473`.
- Channel ID: `-80754917069377`.
- Transport implementation: `sadovod_max/max_delivery.py`; no message sent during development.
- Source of token: runtime Lockbox environment variable `MAX_TOKEN`.
- Timezone: Europe/Moscow. 18:00 daily combined day report plus tomorrow's scheduled post, and Sunday 08:00 additional weekly report. No daily morning reminder.
- Use a YDB outbox with unique delivery_key, retry for failed sends, and a complete audit of attempts and responses. Guard against duplicate timer invocations with an atomic claim/lease, not a check-then-send race.
- A scheduled post must be explicitly approved; no automatic publishing is currently enabled.
- Derive view/subscriber deltas only after taking periodic snapshots. Do not invent day/week metrics before snapshots exist.

## Confirmed limitation
Current `.github/workflows/deploy.yml` has an invalid YAML line introduced during failed HTTP diagnostic handling. The deployment workflow is not presently healthy. No automatic notifications or publication timers are enabled. Do not interpret this plan or transport module as a deployed working bot.

## Security
- Avoid an unauthenticated HTTP function endpoint for group messages.
- Do not give GitHub write access to unrelated CRM or Pro resources.
- Do not put MAX API token in GitHub, logs, or Cloud Shell command history.
- Group notification content is visible to both administrators; no DM to Oleg is configured.
