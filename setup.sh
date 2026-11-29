#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
# Read-only diagnostics. No posts are sent or edited.
command -v yc >/dev/null || { echo "Yandex CLI missing"; exit 1; }
command -v python3 >/dev/null || { echo "Python3 missing"; exit 1; }
CLOUD_ID=$(yc config get cloud-id)
echo "Cloud ID: $CLOUD_ID"
read -rp "Create or reuse independent folder sadovod-max? Type yes: " CONFIRM
[[ "$CONFIRM" == "yes" ]] || exit 0
FOLDER_ID=$(yc resource-manager folder list --cloud-id "$CLOUD_ID" --format json | python3 -c 'import json,sys;print(next((x["id"] for x in json.load(sys.stdin) if x.get("name")=="sadovod-max"),""))')
if [[ -z "$FOLDER_ID" ]]; then
  FOLDER_ID=$(yc resource-manager folder create --cloud-id "$CLOUD_ID" --name sadovod-max --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')
fi
echo "Folder: $FOLDER_ID"
SA_ID=$(yc iam service-account list --folder-id "$FOLDER_ID" --format json | python3 -c 'import json,sys;print(next((x["id"] for x in json.load(sys.stdin) if x.get("name")=="sadovod-max-runtime"),""))')
if [[ -z "$SA_ID" ]]; then
  SA_ID=$(yc iam service-account create --folder-id "$FOLDER_ID" --name sadovod-max-runtime --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')
fi
echo "Service account: $SA_ID"
SECRET_ID=$(yc lockbox secret list --folder-id "$FOLDER_ID" --format json | python3 -c 'import json,sys;print(next((x["id"] for x in json.load(sys.stdin) if x.get("name")=="sadovod-max-token"),""))')
if [[ -z "$SECRET_ID" ]]; then
  echo "Paste MAX API token (input hidden):"
  read -rs MAX_TOKEN
  echo
  [[ -n "$MAX_TOKEN" ]] || { echo "Empty token"; exit 1; }
  PAYLOAD=$(MAX_TOKEN="$MAX_TOKEN" python3 -c 'import json,os;print(json.dumps([{"key":"token","text_value":os.environ["MAX_TOKEN"]}]))')
  unset MAX_TOKEN
  SECRET_ID=$(yc lockbox secret create --folder-id "$FOLDER_ID" --name sadovod-max-token --payload "$PAYLOAD" --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')
  unset PAYLOAD
fi
yc lockbox secret add-access-binding "$SECRET_ID" --role lockbox.payloadViewer --subject "serviceAccount:$SA_ID" >/dev/null || true
VERSION_ID=$(yc lockbox secret list-versions "$SECRET_ID" --format json | python3 -c 'import json,sys;xs=json.load(sys.stdin);print(next((x["id"] for x in reversed(xs) if x.get("status") in ("ACTIVE",None)),""))')
[[ -n "$VERSION_ID" ]] || { echo "No active Lockbox version"; exit 1; }
FUNCTION_ID=$(yc serverless function list --folder-id "$FOLDER_ID" --format json | python3 -c 'import json,sys;print(next((x["id"] for x in json.load(sys.stdin) if x.get("name")=="sadovod-max-diagnostics"),""))')
if [[ -z "$FUNCTION_ID" ]]; then
  FUNCTION_ID=$(yc serverless function create --folder-id "$FOLDER_ID" --name sadovod-max-diagnostics --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')
fi
TMP_DIR=$(mktemp -d)
trap 'rm -rf "$TMP_DIR"' EXIT
python3 - "sadovod_max/handler.py" "$TMP_DIR/function.zip" <<'PY'
import sys
from zipfile import ZipFile,ZIP_DEFLATED
with ZipFile(sys.argv[2],"w",ZIP_DEFLATED) as z:z.write(sys.argv[1],"handler.py")
PY
yc serverless function version create --folder-id "$FOLDER_ID" --function-id "$FUNCTION_ID" --runtime python312 --entrypoint handler.handler --memory 128m --execution-timeout 20s --source-path "$TMP_DIR/function.zip" --service-account-id "$SA_ID" --secret "environment-variable=MAX_TOKEN,id=$SECRET_ID,version-id=$VERSION_ID,key=token"
echo "Diagnostic function: $FUNCTION_ID"
yc serverless function invoke "$FUNCTION_ID" --folder-id "$FOLDER_ID" --data '{"action":"health"}' || true
echo "No scheduled jobs and no public API were created."
