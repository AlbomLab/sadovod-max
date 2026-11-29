# Sadovod MAX — CI/CD and read-only integration

## Verified existing resources
- MAX channel: `Садовод на Короткой`, chat ID `-80754917069377`
- MAX admin bot: `@se13902381_1_bot`, bot ID `570919888`
- Yandex folder: `b1gr65vlovetngc4kt2m`
- Function: `sadovod-max-diagnostics`, ID `d4e8im3oab36blk0kga9`
- Runtime service account: `aje8bpkts4c8tu2t2i56`
- Lockbox secret: `e6q06ekb0omoi4ijv6oi`; no token values in GitHub.

## One-time GitHub → Yandex Cloud setup (no token copying)
1. In **Yandex Cloud > IAM**, create a **separate** service account `sadovod-max-deployer` in folder `sadovod-max`. Assign this account only the folder-scoped roles `functions.editor`, `iam.serviceAccounts.user` (to attach the runtime service account), and `lockbox.viewer` (to resolve the latest Lockbox version).
2. In **IAM > Workload identity federations**, create OIDC federation with issuer `https://token.actions.githubusercontent.com`, audience `https://github.com/AlbomLab`, JWKS URL `https://token.actions.githubusercontent.com/.well-known/jwks`.
3. In the deployer service account, **link federation** with exact external subject `repo:AlbomLab/sadovod-max:ref:refs/heads/main`. Do not create a broad `repo:AlbomLab/*` credential.
4. In **GitHub > AlbomLab/sadovod-max > Settings > Secrets and variables > Actions > Variables**, create:
   - `YC_DEPLOY_SA_ID` = the ID of the **deployer** service account (not the runtime service account).
   - `YC_CICD_READY` = `true` (only after the federation, credential and roles are configured).
5. Any later push affecting `sadovod_max/handler.py` or `.github/workflows/deploy.yml` will deploy the existing read-only function. A manual run from Actions is also supported.

## Protection
- The GitHub workflow never contains MAX token content, and it must never print Lockbox payloads.
- No API Gateway or public unauthenticated endpoint is created.
- No publication, deletion, edits, schedules, or background MAX polling are enabled.
- Workflow intentionally stays skipped until `YC_CICD_READY=true`.
- Official Yandex docs: https://yandex.cloud/en/docs/iam/tutorials/ci-cd-github-functions

## Cloud Shell archive export
Cloud Shell's mounted filesystem may reject chmod. `sadovod_max/sync_readonly.py` no longer requires chmod. This script exports local history and does not place it into persistent YDB. For unattended sync, use a database and timer trigger; not yet implemented.
