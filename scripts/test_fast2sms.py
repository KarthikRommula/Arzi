"""Send one test SMS through Fast2SMS's Quick SMS API, using only the approved wording.

Fast2SMS approved Arzi's "letter is ready" SMS for the Quick SMS route (route ``q``) on
9 December 2026, on one condition: use only the sample values shared with them during the
review. Anything else in the variable fields may be rejected as suspicious. So this script
does not take a free-form name, document type or link: it sends one of the two approved
samples, word for word.

Approved wording:
    Dear {name}, your {document} has been successfully generated.
    Download your document here: {link}. - Arzi

Fast2SMS also asked that every SMS end with the organisation's name, hence "- Arzi".

The API key is read from ``FAST2SMS_API_KEY`` in ``.env`` (or the environment) and is never
printed.

Usage (from the repo root):
    uv run python scripts/test_fast2sms.py --to 9XXXXXXXXX --dry-run      # show, don't send
    uv run python scripts/test_fast2sms.py --balance                      # wallet only
    uv run python scripts/test_fast2sms.py --to 9XXXXXXXXX --sample 2     # send sample 2
    uv run python scripts/test_fast2sms.py --status <REQUEST_ID>          # delivery report

API reference: https://docs.fast2sms.com/reference/quick-sms
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime

import aiohttp
from pydantic import BaseModel, ConfigDict, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

SEND_URL = "https://www.fast2sms.com/dev/bulkV2"
WALLET_URL = "https://www.fast2sms.com/dev/wallet"
# Delivery report for one request_id (covers SMS sent in the last 7 days).
DLR_URL = "https://www.fast2sms.com/dev/dlr/{request_id}"
TIMEOUT = aiohttp.ClientTimeout(total=20)

# The exact sentence Fast2SMS reviewed. Do not reword it: a change needs a fresh review.
TEMPLATE = (
    "Dear {name}, your {document} has been successfully generated. "
    "Download your document here: {link}. - Arzi"
)


@dataclass(frozen=True)
class Sample:
    """One set of variable values that Fast2SMS approved."""

    name: str
    document: str
    link: str


# The only values Fast2SMS approved for the variables (Sample SMS 1 and 2 in the review).
APPROVED_SAMPLES: dict[int, Sample] = {
    1: Sample("Priya", "Performance Letter", "https://arzi.online/ARZ-8X29K"),
    2: Sample("Rahul", "Complaint Letter", "https://arzi.online/ARZ-9P42M"),
}

# An Indian mobile number: 10 digits starting 6 to 9 (no +91, no spaces).
MOBILE = re.compile(r"[6-9]\d{9}")


class Fast2SmsSettings(BaseSettings):
    """Reads the Fast2SMS key from the environment or the repo's gitignored .env."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    fast2sms_api_key: SecretStr | None = None


class Fast2SmsReply(BaseModel):
    """Fast2SMS's JSON answer. Success: return, request_id, message. Errors: status_code."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    ok: bool = False
    request_id: str | None = None
    message: list[str] | str | None = None
    status_code: int | None = None
    wallet: str | None = None
    sms_count: int | None = None

    @classmethod
    def parse(cls, data: object) -> Fast2SmsReply:
        """Build a reply from the raw JSON, mapping Fast2SMS's ``return`` field to ``ok``."""
        if not isinstance(data, dict):
            return cls(message=str(data))
        fields = dict(data)
        fields["ok"] = str(fields.pop("return", "false")).lower() == "true"
        return cls.model_validate(fields)

    def text(self) -> str:
        """The reply's message as one line."""
        if isinstance(self.message, list):
            return "; ".join(self.message)
        return self.message or ""


class Fast2SmsError(RuntimeError):
    """Fast2SMS refused the request or could not be reached."""


def build_message(sample: Sample) -> str:
    """Fill the approved template with an approved sample."""
    return TEMPLATE.format(name=sample.name, document=sample.document, link=sample.link)


def mask(value: str) -> str:
    """Show only the last four characters of a number or key."""
    return "…" + value[-4:]


async def _post(
    http: aiohttp.ClientSession, url: str, key: str, body: dict | None
) -> Fast2SmsReply:
    """POST to Fast2SMS and return its parsed reply, raising on any refusal."""
    try:
        async with http.post(url, headers={"authorization": key}, json=body) as resp:
            data = await resp.json(content_type=None)
            status = resp.status
    except (aiohttp.ClientError, TimeoutError) as exc:
        raise Fast2SmsError(f"could not reach Fast2SMS: {exc!r}") from exc
    except ValueError as exc:  # body was not JSON
        raise Fast2SmsError(f"Fast2SMS sent a non-JSON reply (HTTP {status})") from exc

    reply = Fast2SmsReply.parse(data)
    if status != 200 or not reply.ok:
        code = f", code {reply.status_code}" if reply.status_code else ""
        raise Fast2SmsError(f"Fast2SMS refused it (HTTP {status}{code}): {reply.text()}")
    return reply


async def wallet_balance(http: aiohttp.ClientSession, key: str) -> Fast2SmsReply:
    """Ask Fast2SMS for the wallet balance."""
    return await _post(http, WALLET_URL, key, None)


async def send_quick_sms(
    http: aiohttp.ClientSession, key: str, number: str, text: str
) -> Fast2SmsReply:
    """Send one SMS on the Quick SMS route (no DLT template needed)."""
    body = {"route": "q", "message": text, "numbers": number}
    return await _post(http, SEND_URL, key, body)


async def delivery_report(http: aiohttp.ClientSession, key: str, request_id: str) -> object:
    """Fetch the delivery report for one request_id, as Fast2SMS returns it.

    Fast2SMS documents this reply only as a picture, so it is returned raw rather than
    squeezed into a model whose field names would be guesses.
    """
    url = DLR_URL.format(request_id=request_id)
    try:
        async with http.get(url, headers={"authorization": key}) as resp:
            status = resp.status
            data = await resp.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError) as exc:
        raise Fast2SmsError(f"could not reach Fast2SMS: {exc!r}") from exc
    except ValueError as exc:  # body was not JSON
        raise Fast2SmsError(f"Fast2SMS sent a non-JSON reply (HTTP {status})") from exc
    if status != 200:
        raise Fast2SmsError(f"Fast2SMS refused it (HTTP {status}): {mask_numbers(str(data))}")
    return data


def mask_numbers(text: str) -> str:
    """Hide all but the last four digits of every phone number in a piece of text."""
    return re.sub(r"\b(?:91)?[6-9]\d{5}(\d{4})\b", r"…\1", text)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Read the command line."""
    p = argparse.ArgumentParser(description="Send one approved test SMS through Fast2SMS.")
    p.add_argument("--to", help="10-digit Indian mobile number, e.g. 9876543210")
    p.add_argument(
        "--sample",
        type=int,
        choices=sorted(APPROVED_SAMPLES),
        default=1,
        help="approved sample to send (1: Priya, Performance Letter; 2: Rahul, Complaint Letter)",
    )
    p.add_argument("--dry-run", action="store_true", help="print the SMS and stop; sends nothing")
    p.add_argument("--balance", action="store_true", help="only show the wallet balance")
    p.add_argument("--status", metavar="REQUEST_ID", help="show the delivery report of a sent SMS")
    args = p.parse_args(argv)

    if args.status and not re.fullmatch(r"[A-Za-z0-9]+", args.status):
        p.error("--status takes the Request ID printed when the SMS was sent, e.g. SyuUGg0GpiARHXL")
    if not (args.balance or args.status):
        if not args.to:
            p.error("--to is required unless you pass --balance")
        args.to = args.to.strip().removeprefix("+91").replace(" ", "")
        if not MOBILE.fullmatch(args.to):
            p.error("--to must be a 10-digit Indian mobile number starting 6, 7, 8 or 9")
    return args


async def main(argv: list[str] | None = None) -> int:
    """Run the test; returns the process exit code."""
    args = parse_args(argv)
    text = build_message(APPROVED_SAMPLES[args.sample])

    if not (args.balance or args.status):
        print(f"To:      {mask(args.to)}")
        print(f"Sample:  {args.sample}")
        print(f"Message: {text}")
        parts = "1 SMS" if len(text) <= 160 else "more than 1 SMS"
        print(f"Length:  {len(text)} characters ({parts})")
        if args.dry_run:
            print("\nDry run: nothing sent.")
            return 0

    secret = Fast2SmsSettings().fast2sms_api_key
    if secret is None or not secret.get_secret_value().strip():
        print("FAST2SMS_API_KEY is not set. Add it to .env (see .env.example).", file=sys.stderr)
        return 2
    key = secret.get_secret_value().strip()

    async with aiohttp.ClientSession(timeout=TIMEOUT) as http:
        try:
            if args.status:
                report = await delivery_report(http, key, args.status)
                print(f"Delivery report for {args.status}:")
                print(mask_numbers(json.dumps(report, indent=2, ensure_ascii=False)))
                return 0

            wallet = await wallet_balance(http, key)
            print(f"\nWallet:  ₹{wallet.wallet} (about {wallet.sms_count} SMS)")
            if args.balance:
                return 0

            started = time.perf_counter()
            reply = await send_quick_sms(http, key, args.to, text)
            took = time.perf_counter() - started
        except Fast2SmsError as exc:
            print(f"\nFailed:  {exc}", file=sys.stderr)
            return 1

    print(f"\nSent at:    {datetime.now():%d %b %Y %H:%M:%S}")
    print(f"API answer: {reply.text()} (in {took:.2f}s)")
    print(f"Request ID: {reply.request_id}")
    print("Now time the delivery on the phone. Fast2SMS says 3 to 5 seconds is normal;")
    print("quote the Request ID to support@fast2sms.com if it takes minutes.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
