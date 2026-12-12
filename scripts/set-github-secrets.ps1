# Copies the deploy settings from the local .env into the GitHub repo's Actions secrets and
# variables, so .github/workflows/deploy.yml can deploy. Values are piped to gh on stdin and are
# never printed. Run it signed in to gh as an account that administers the repo:
#   gh auth login            (or: gh auth switch)
#   .\scripts\set-github-secrets.ps1
param(
    [string]$Repo = "KarthikRommula/Arzi",
    [string]$EnvFile = (Join-Path $PSScriptRoot "..\.env")
)
$ErrorActionPreference = "Stop"

$values = @{}
foreach ($line in Get-Content -LiteralPath $EnvFile -Encoding utf8) {
    if ($line -match '^\s*([A-Z0-9_]+)\s*=\s*(.*)$') { $values[$Matches[1]] = $Matches[2].Trim() }
}

$secrets = "SARVAM_API_KEY", "SARVAM_AGENTS_API_KEY", "ARZI_WEB_AWS_ACCESS_KEY_ID", "ARZI_WEB_AWS_SECRET_ACCESS_KEY", "ARZI_ADMIN_PASSWORD", "ARZI_COMPANY_PASSWORD"
$variables = "SARVAM_ORG_ID", "SARVAM_WORKSPACE_ID", "SARVAM_APP_ID", "AWS_DEPLOY_ROLE_ARN"

foreach ($name in $secrets + $variables) {
    if (-not $values[$name]) { throw "$name is missing from $EnvFile" }
}
# Calls to employees from the company portal: set only when .env has them.
$variables += @("SARVAM_CALLER_APP_ID", "SARVAM_CALLER_VERSION", "SARVAM_CONNECTION_ID") | Where-Object { $values[$_] }

foreach ($name in $secrets) {
    $values[$name] | gh secret set $name --repo $Repo
    if ($LASTEXITCODE -ne 0) { throw "could not set secret $name" }
    Write-Host "secret   $name set"
}
foreach ($name in $variables) {
    $values[$name] | gh variable set $name --repo $Repo
    if ($LASTEXITCODE -ne 0) { throw "could not set variable $name" }
    Write-Host "variable $name set"
}
