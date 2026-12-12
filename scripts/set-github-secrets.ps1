# Copies the deploy settings from the local .env into the GitHub repo's Actions secrets and
# variables. The work is done by set_github_secrets.py: a Windows PowerShell pipe would put a
# byte-order mark in front of every value. Run it signed in to gh as a repo admin:
#   .\scripts\set-github-secrets.ps1
uv run python (Join-Path $PSScriptRoot "set_github_secrets.py")
if ($LASTEXITCODE -ne 0) { throw "could not copy the settings to GitHub" }
