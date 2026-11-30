#!/usr/bin/env bash
# One-time isolated YDB provisioning. Requires a Yandex Cloud administrator.
# No changes to CRM or AlbomLab Pro resources.
set -euo pipefail
FOLDER_ID="b1gr65vlovetngc4kt2m"
DB_NAME="sadovod-max-db"
RUNTIME_SA="aje8bpkts4c8tu2t2i56"

command -v yc >/dev/null || { echo "yc CLI is required" >&2; exit 1; }
if yc ydb database get --name "$DB_NAME" --folder-id "$FOLDER_ID" >/dev/null 2>&1; then
  echo "Existing isolated database found: $DB_NAME"
else
  echo "Creating serverless YDB in folder $FOLDER_ID"
  yc ydb database create --name "$DB_NAME" --serverless --folder-id "$FOLDER_ID"
fi
echo "Granting runtime SA database-scoped access"
yc ydb database add-access-binding --name "$DB_NAME" --folder-id "$FOLDER_ID" \
  --role ydb.editor --service-account-id "$RUNTIME_SA"

echo "Database connection metadata (not credentials):"
yc ydb database get --name "$DB_NAME" --folder-id "$FOLDER_ID" --format json |
  python3 -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps({k:d.get(k) for k in ("id","name","endpoint","database_path","status")},indent=2))'
echo "NOTE: Schema migration and notification timers are not run by this script."
