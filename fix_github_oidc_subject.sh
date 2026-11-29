#!/usr/bin/env bash
set -Eeuo pipefail

FOLDER_ID="b1gr65vlovetngc4kt2m"
SA_ID="aje2usf7lr71bv51stn8"
FEDERATION_ID="aje3l35ur5ep18j8hdu1"
EXPECTED="repo:AlbomLab@360269857/sadovod-max@1476732715:ref:refs/heads/main"
OLD="repo:AlbomLab/sadovod-max:ref:refs/heads/main"

name="$(yc resource-manager folder get "$FOLDER_ID" --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["name"])')"
[[ "$name" == "sadovod-max" ]] || { echo "Folder mismatch"; exit 1; }

echo "Checking existing federated credentials..."
creds="$(yc iam workload-identity federated-credential list --service-account-id "$SA_ID" --format json)"
current="$(printf '%s' "$creds" | python3 -c 'import sys,json;print(next((c["id"] for c in json.load(sys.stdin) if c.get("external_subject_id")=="repo:AlbomLab@360269857/sadovod-max@1476732715:ref:refs/heads/main"),""))')"
if [[ -z "$current" ]]; then
  echo "Adding exact GitHub immutable OIDC subject..."
  current="$(yc iam workload-identity federated-credential create --service-account-id "$SA_ID" --federation-id "$FEDERATION_ID" --external-subject-id "$EXPECTED" --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')"
fi
echo "Verified new credential ID: $current"

old_id="$(printf '%s' "$creds" | python3 -c 'import sys,json;print(next((c["id"] for c in json.load(sys.stdin) if c.get("external_subject_id")=="repo:AlbomLab/sadovod-max:ref:refs/heads/main"),""))')"
if [[ -n "$old_id" && "$old_id" != "$current" ]]; then
  yc iam workload-identity federated-credential delete "$old_id" >/dev/null
  echo "Removed obsolete plain-name subject credential."
fi
echo "OIDC_SUBJECT: FIXED"
echo "EXPECTED_SUBJECT: $EXPECTED"
echo "No API token changed; no MAX messages touched."
