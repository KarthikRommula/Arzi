"""Set the stored cost of finished calls to what Sarvam charged, in the DynamoDB calls table.

Before, a call's cost came from Arzi's own price formula; it is now Sarvam's own ``usage_cost``
and ``telephony_cost``. Calls stored earlier keep the old figure until this script rewrites it.

Safe by default: without ``--apply`` it only reads and prints what it WOULD change.

    uv run python scripts/backfill_call_costs.py --costs <sarvam-costs.json>
    uv run python scripts/backfill_call_costs.py --costs <sarvam-costs.json> --apply --backup <f>

The costs file holds Sarvam's own figures (its analytics report); nothing is worked out here.
AWS access comes from the AWS profile; no secret is printed.
A call is changed only if it is finished, the costs file has Sarvam's figure for it. Each
call is rewritten only if it is unchanged since it was read (a conditional write), and its
caller's running ``total_cost`` is adjusted by the difference, so the two never drift apart.
"""

import argparse
import asyncio
import json
import os
import sys
from collections.abc import Iterable
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import boto3
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

from arzi.calls.models import CallRecord, billed_cost
from arzi.calls.store import DynamoCallStore
from arzi.core.config import Settings

PROFILE = os.environ.get("AWS_PROFILE", "intellioai-prod")


def _masked(phone: str) -> str:
    return f"{phone[:3]}******{phone[-4:]}"


def _scan_calls(table: Any) -> list[dict[str, Any]]:
    """Every call item (not the per-caller USER items), paginated."""
    items: list[dict[str, Any]] = []
    kwargs: dict[str, Any] = {"FilterExpression": Attr("sk").begins_with("CALL#")}
    while True:
        resp = table.scan(**kwargs)
        items.extend(resp.get("Items", []))
        last = resp.get("LastEvaluatedKey")
        if not last:
            return items
        kwargs["ExclusiveStartKey"] = last


def _sums(records: Iterable[CallRecord]) -> dict[str, Decimal]:
    """Each caller's calls' costs added up."""
    totals: dict[str, Decimal] = {}
    for r in records:
        totals[r.phone] = totals.get(r.phone, Decimal(0)) + (r.cost.total if r.cost else 0)
    return totals


def _drift(table: Any, expected: dict[str, Decimal]) -> dict[str, tuple[Decimal, Decimal]]:
    """Callers whose stored running total differs from ``expected``: phone -> (stored, wanted)."""
    resp = table.scan(FilterExpression=Attr("sk").eq("USER"))
    out: dict[str, tuple[Decimal, Decimal]] = {}
    for u in resp.get("Items", []):
        have = Decimal(str(u.get("total_cost", 0)))
        want = expected.get(u["phone"], Decimal(0))
        if have != want:
            out[u["phone"]] = (u["total_cost"], want)
    return out


async def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="write the changes (default: dry run)")
    ap.add_argument(
        "--costs",
        type=Path,
        required=True,
        help="JSON of Sarvam's usage_cost and telephony_cost per interaction",
    )
    ap.add_argument("--backup", type=Path, help="with --apply: file to save the old values in")
    args = ap.parse_args()
    if args.apply and not args.backup:
        print("--apply needs --backup <file> so the old values can be put back")
        return 2

    settings = Settings()
    sarvam = json.loads(args.costs.read_text(encoding="utf-8"))["costs"]
    print(f"{len(sarvam)} interactions with Sarvam's own cost figures")

    session = boto3.Session(profile_name=PROFILE, region_name=settings.aws_region)
    table = session.resource("dynamodb").Table(settings.dynamodb_table)
    items = _scan_calls(table)
    print(f"{settings.dynamodb_table} holds {len(items)} call items\n")

    skipped = {"open": 0, "no interaction id": 0, "not in Sarvam's list": 0, "no Sarvam cost": 0}
    changes: list[tuple[dict[str, Any], CallRecord, CallRecord]] = []
    same = 0
    all_recs = [CallRecord.model_validate_json(i["data"]) for i in items]
    for item, rec in zip(items, all_recs, strict=True):
        if rec.is_open:
            skipped["open"] += 1
            continue
        if not rec.interaction_id:
            skipped["no interaction id"] += 1
            continue
        figures = sarvam.get(rec.interaction_id)
        if figures is None:
            skipped["not in Sarvam's list"] += 1
            continue
        new = billed_cost(
            Decimal(str(figures["usage_cost"])), Decimal(str(figures["telephony_cost"]))
        )
        if new is None:
            skipped["no Sarvam cost"] += 1
            continue
        old = rec.cost
        if old is not None and (old.agent, old.phone, old.total) == (
            new.agent,
            new.phone,
            new.total,
        ):
            same += 1
            continue
        changes.append((item, rec, rec.model_copy(update={"cost": new})))

    print(f"{'call':<16}{'channel':<8}{'secs':>6}{'stored':>9}{'Sarvam':>9}{'change':>9}  caller")
    old_sum = new_sum = Decimal(0)
    for _, before, after in changes:
        o = before.cost.total if before.cost else Decimal(0)
        n = after.cost.total if after.cost else Decimal(0)
        old_sum, new_sum = old_sum + o, new_sum + n
        print(
            f"{before.call_id:<16}{before.channel:<8}{before.seconds or 0:>6}"
            f"{o:>9}{n:>9}{n - o:>+9}  {_masked(before.phone)}"
        )
    print(
        f"\n{len(changes)} to change, {same} already right; skipped: "
        + ", ".join(f"{n} {why}" for why, n in skipped.items() if n)
    )
    print(f"stored total {old_sum} -> Sarvam total {new_sum} (difference {new_sum - old_sum:+})")

    # Each caller's running total must equal the sum of their calls' costs (as they will be).
    after_by_id = {before.call_id: after for _, before, after in changes}
    expected = _sums(after_by_id.get(r.call_id, r) for r in all_recs)
    drift = _drift(table, expected)
    for phone, (have, want) in drift.items():
        print(f"caller {_masked(phone)}: running total {have} -> {want}")
    if not drift:
        print("every caller's running total already equals the sum of their calls")

    if not args.apply:
        print("\nDry run: nothing was written. Run again with --apply --backup <file> to write.")
        return 0
    if not changes and not drift:
        print("Nothing to write.")
        return 0

    args.backup.write_text(
        json.dumps(
            {
                "saved_at": datetime.now(UTC).isoformat(),
                "calls": [
                    {"phone": it["phone"], "sk": it["sk"], "data": it["data"]}
                    for it, _, _ in changes
                ],
                "user_totals": {p: str(have) for p, (have, _) in drift.items()},
            },
            indent=1,
        ),
        encoding="utf-8",
    )
    print(f"\nOld values saved in {args.backup}")

    written, conflicts = 0, 0
    for item, before, after in changes:
        new_data = DynamoCallStore._item(after)["data"]
        try:
            table.update_item(
                Key={"phone": item["phone"], "sk": item["sk"]},
                UpdateExpression="SET #d = :new",
                ConditionExpression="#d = :old",
                ExpressionAttributeNames={"#d": "data"},
                ExpressionAttributeValues={":new": new_data, ":old": item["data"]},
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
            conflicts += 1
            print(f"changed meanwhile, left alone: {before.call_id}")
            continue
        written += 1
    print(f"Wrote {written} calls; {conflicts} left alone because they changed meanwhile.")

    # Totals last, worked out from what is now stored, so they match even if a call was skipped.
    stored = _sums(CallRecord.model_validate_json(i["data"]) for i in _scan_calls(table))
    fixed = 0
    for phone, (have, want) in _drift(table, stored).items():
        try:
            table.update_item(
                Key={"phone": phone, "sk": "USER"},
                UpdateExpression="SET total_cost = :v",
                ConditionExpression="total_cost = :old",
                ExpressionAttributeValues={":v": want, ":old": have},
            )
            fixed += 1
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
            print(f"running total changed meanwhile, left alone: {_masked(phone)}")
    print(f"Fixed {fixed} running totals.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
