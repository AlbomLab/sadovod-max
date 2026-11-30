# Provisioning boundary

The connected GitHub API can edit repository source files but cannot authenticate as a Yandex Cloud administrator. No database, timers or access bindings are created simply by adding these instructions.

Required isolated infrastructure in folder `b1gr65vlovetngc4kt2m`:
- YDB serverless database `sadovod-max-db`.
- Tables defined in `schema.yql`, applied only after obtaining actual database endpoint and path.
- Runtime service account `aje8bpkts4c8tu2t2i56` with database-scoped YDB permissions.
- Timers to call the notification function: daily 15:00 UTC / 18:00 Europe/Moscow; Sunday 05:00 UTC / 08:00 Europe/Moscow.
- Dedicated notification handler and runtime Lockbox MAX token; no automatic publication.

Deploy checks before enabling a timer:
1. A successful GitHub Actions deployment (current `deploy.yml` has a YAML defect).
2. All unit tests passing and actual cloud runtime dependencies bundled.
3. DB schema applied and atomic outbox claim tested.
4. MAX recipient verified without sending a message.
5. One authorized test notification and delivery log confirmation.

Keep `notification_schedule.json:delivery_enabled=false` until those conditions hold. Never create live schedule timers pointing to the current read-only diagnostics handler. It does not implement notification actions.
