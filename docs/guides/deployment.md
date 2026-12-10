# Deployment

Every deployment goes through GitHub Actions. Nothing is deployed from a laptop.

## What a push to `main` does

[`.github/workflows/deploy.yml`](../../.github/workflows/deploy.yml):

1. **Checks:** `ruff format --check`, `ruff check`, `pytest`.
2. **Image:** builds the Dockerfile and pushes `arzi-web:<commit sha>` to ECR (`ap-south-1`).
3. **Lightsail:** creates a new deployment of the container service `arzi` with that image and
   its settings, health-checked on `/healthz`.
4. **Waits** until the new deployment is live and `/healthz` answers.

It can also be run by hand from the Actions tab (`workflow_dispatch`).

GitHub signs in to AWS with OIDC as the role `arzi-github-deploy`, which may only push the
`arzi-web` image and update Lightsail, and only from `main`. No AWS deploy key is stored in GitHub.

## One-time setup

| What | How |
|---|---|
| Calls table and the website's AWS user | `infra/arzi-calls.yaml` (stack `arzi-calls`): DynamoDB `arzi-calls` and the IAM user `arzi-web`, allowed only on that table |
| GitHub deploy role | `infra/github-deploy.yaml` (stack `arzi-github-deploy`), trusting the account's GitHub OIDC provider |
| GitHub secrets and variables | `.\scripts\set-github-secrets.ps1`, run while signed in to `gh` as a repo admin. It copies from `.env`: secrets `SARVAM_API_KEY`, `SARVAM_AGENTS_API_KEY`, `ARZI_WEB_AWS_ACCESS_KEY_ID`, `ARZI_WEB_AWS_SECRET_ACCESS_KEY`; variables `SARVAM_ORG_ID`, `SARVAM_WORKSPACE_ID`, `SARVAM_APP_ID`, `AWS_DEPLOY_ROLE_ARN`. For calls from the company portal, if they are in `.env`: variables `SARVAM_CALLER_APP_ID`, `SARVAM_CALLER_VERSION`, `SARVAM_CONNECTION_ID` |

Both stacks use the `intellioai-prod` AWS profile in `ap-south-1`. The tables and roles are kept
if a stack is deleted (the table has `DeletionPolicy: Retain`).

## Rolling back

Re-run the workflow for an earlier commit (Actions → deploy → the run → "Re-run all jobs"), or
revert the commit on `main`. Each image is tagged with its commit, so earlier images stay in ECR.

## Rotating a secret

Change the value in `.env`, run `.\scripts\set-github-secrets.ps1` again, then re-run the
workflow. For the
`arzi-web` AWS key, create a new key for the user, update `.env`, deploy, then delete the old key.
