# Implementation status — 2026-11-29

## Verified from MAX / user-run tests
- Bot identity `570919888` and channel `-80754917069377`
- Direct MAX read requests to `/me`, `/chats/{id}`, `/messages` were HTTP 200.
- GitHub Actions deploy #5 completed successfully after the Yandex OIDC subject correction.

## Implemented in source
- `sadovod_max/history.py`: post ID deduplication, pagination boundaries, calendar validation.
- `sadovod_max/handler.py`: `channel_preview` returns up to 20 recent posts, read-only. This has been committed; runtime success is not yet independently confirmed.
- `schema.yql`: three tables in a dedicated YDB (not applied).
- `sadovod_max/ydb_store.py`: YDB archive and draft-calendar upsert methods (not deployed or exercised against YDB).
- `calendar_plan.json`: partial planning metadata only, all items unverified.
- `tests/test_history.py`: unit tests, wired into GitHub deployment workflow.

## Not configured
- No YDB database has been created by this repository.
- The existing GitHub OIDC deploy account has functions.editor, lockbox.viewer and rights to attach the runtime service account, but **does not have** `ydb.editor` or rights to grant itself additional IAM roles.
- Neither a timer trigger nor an unattended sync run has been configured.
- No ChatGPT plugin or authenticated API has been set up.
- No schedule/publication/deletion calls to MAX have been implemented.

## Security principles
- Never put MAX token, Lockbox payloads or raw channel archive in GitHub.
- Never share an unauthenticated API endpoint for personal/channel data.
- Keep any new YDB in folder `sadovod-max` `b1gr65vlovetngc4kt2m`, not in AlbomLab/CRM.
- Prefer idempotent updates and verifiable read-only checks before enabling timers.

## Update 2026-11-30
- Implemented evening digest formatting (18:00 Moscow) with tomorrow's planned item, plus Sunday 08:00 weekly report; removed daily 06:00 reminder.
- Added pure aggregate module `sadovod_max/report_service.py` and tests. No snapshots are fabricated; missing baseline displays unavailable.
- Added direct MAX group delivery transport copied conceptually from AlbomLab Pro and CRM, currently uncalled in production.
- Group destination `-81819120849473` configured but bot group read/write not verified end to end.
- IMPORTANT: `.github/workflows/deploy.yml` currently contains malformed YAML in diagnostic step; deployment does not run. GitHub connector has blocked attempted in-place repairs; this must be fixed before cloud rollout.
- YDB/trigger creation remains blocked by lack of cloud admin IAM permissions for deployed GitHub service account. No new DB or triggers created.
- All notification delivery and automatic publication remain disabled.
