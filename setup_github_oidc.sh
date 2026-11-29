#!/usr/bin/env bash
set -Eeuo pipefail

FOLDER_ID="b1gr65vlovetngc4kt2m"
RUNTIME_SA_ID="aje8bpkts4c8tu2t2i56"
NAME="sadovod-max-deployer"
FEDERATION_NAME="sadovod-max-github"
EXTERNAL_SUBJECT="repo:AlbomLab/sadovod-max:ref:refs/heads/main"
AUDIENCE="https://github.com/AlbomLab"

command -v yc >/dev/null || { echo "ERROR: yc CLI missing"; exit 1; }
command -v python3 >/dev/null || { echo "ERROR: Python3 missing"; exit 1; }
json_id() {
  python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])'
}

echo "Checking exact folder: $FOLDER_ID"
FOLDER_NAME="$(yc resource-manager folder get "$FOLDER_ID" --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["name"])')"
[[ "$FOLDER_NAME" == "sadovod-max" ]] || { echo "ERROR: folder name mismatch: $FOLDER_NAME"; exit 1; }

echo "1/4: Deploy service account"
SA_ID="$(yc iam service-account list --folder-id "$FOLDER_ID" --format json | python3 -c 'import json,sys;print(next((a["id"] for a in json.load(sys.stdin) if a.get("name")=="sadovod-max-deployer"),""))')"
if [[ -z "$SA_ID" ]]; then
  SA_ID="$(yc iam service-account create --folder-id "$FOLDER_ID" --name "$NAME" --format json | json_id)"
fi

echo "2/4: Restricted permissions"
yc resource-manager folder add-access-binding "$FOLDER_ID" --role functions.editor --subject "serviceAccount:$SA_ID" >/dev/null
yc resource-manager folder add-access-binding "$FOLDER_ID" --role lockbox.viewer --subject "serviceAccount:$SA_ID" >/dev/null
yc iam service-account add-access-binding "$RUNTIME_SA_ID" --role iam.serviceAccounts.user --subject "serviceAccount:$SA_ID" >/dev/null

echo "3/4: GitHub identity federation"
FEDERATION_ID="$(yc iam workload-identity oidc federation list --folder-id "$FOLDER_ID" --format json | python3 -c 'import json,sys;print(next((f["id"] for f in json.load(sys.stdin) if f.get("name")=="sadovod-max-github"),""))')"
if [[ -z "$FEDERATION_ID" ]]; then
  FEDERATION_ID="$(yc iam workload-identity oidc federation create --folder-id "$FOLDER_ID" --name "$FEDERATION_NAME" --issuer "https://token.actions.githubusercontent.com" --audiences "$AUDIENCE" --jwks-url "https://token.actions.githubusercontent.com/.well-known/jwks" --format json | json_id)"
fi

echo "4/4: Credential limited to exact repository and main branch"
CREDENTIAL_ID="$(yc iam workload-identity federated-credential list --service-account-id "$SA_ID" --format json | python3 -c 'import json,sys;print(next((c["id"] for c in json.load(sys.stdin) if c.get("external_subject_id")=="repo:AlbomLab/sadovod-max:ref:refs/heads/main"),""))')"
if [[ -z "$CREDENTIAL_ID" ]]; then
  CREDENTIAL_ID="$(yc iam workload-identity federated-credential create --service-account-id "$SA_ID" --federation-id "$FEDERATION_ID" --external-subject-id "$EXTERNAL_SUBJECT" --format json | json_id)"
fi
echo
echo "SETUP_STATUS: READY"
echo "DEPLOY_SA_ID: $SA_ID"
echo "FEDERATION_ID: $FEDERATION_ID"
echo "CREDENTIAL_ID: $CREDENTIAL_ID"
echo "No MAX token was read; no function was redeployed; no posts were published."
