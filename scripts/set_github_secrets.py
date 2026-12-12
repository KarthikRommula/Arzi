"""Copy the deploy settings from the local .env into the GitHub repo's Actions secrets and
variables, so .github/workflows/deploy.yml can deploy.

Each value is handed to ``gh`` on its standard input, straight from Python: never printed, never on
a command line, and never through a Windows PowerShell pipe (which puts a byte-order mark in front
of the text, so a version number "1" reached the server as "\\ufeff1" and the deploy failed).

Run it signed in to gh as an account that administers the repo:

    uv run python scripts/set_github_secrets.py
"""

import re
import subprocess
import sys
from pathlib import Path

REPO = "KarthikRommula/Arzi"
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
SECRETS = (
    "SARVAM_API_KEY",
    "SARVAM_AGENTS_API_KEY",
    "ARZI_WEB_AWS_ACCESS_KEY_ID",
    "ARZI_WEB_AWS_SECRET_ACCESS_KEY",
    "ARZI_ADMIN_PASSWORD",
    "ARZI_COMPANY_PASSWORD",
)
VARIABLES = ("SARVAM_ORG_ID", "SARVAM_WORKSPACE_ID", "SARVAM_APP_ID", "AWS_DEPLOY_ROLE_ARN")
# set only when .env has them: Fast2SMS, and Sandesh's calls back to employees
OPTIONAL_SECRETS = ("FAST2SMS_API_KEY",)
OPTIONAL_VARIABLES = ("SARVAM_CALLER_APP_ID", "SARVAM_CALLER_VERSION", "SARVAM_CONNECTION_ID")


def read_env(path: Path) -> dict[str, str]:
    """The settings in a .env file, with any byte-order mark taken off."""
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        found = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
        if found:
            values[found.group(1)] = found.group(2).strip().lstrip("﻿")
    return values


def put(kind: str, name: str, value: str) -> None:
    """Set one GitHub secret or variable; the value goes on stdin only."""
    done = subprocess.run(
        ["gh", kind, "set", name, "--repo", REPO], input=value.encode(), capture_output=True
    )
    if done.returncode != 0:
        sys.exit(f"could not set {kind} {name}: {done.stderr.decode(errors='replace').strip()}")
    print(f"{kind:8} {name} set")


def main() -> None:
    values = read_env(ENV_FILE)
    missing = [n for n in (*SECRETS, *VARIABLES) if not values.get(n)]
    if missing:
        sys.exit(f"missing from {ENV_FILE}: {', '.join(missing)}")
    for name in (*SECRETS, *(n for n in OPTIONAL_SECRETS if values.get(n))):
        put("secret", name, values[name])
    for name in (*VARIABLES, *(n for n in OPTIONAL_VARIABLES if values.get(n))):
        put("variable", name, values[name])


if __name__ == "__main__":
    main()
