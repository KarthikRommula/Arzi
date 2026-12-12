"""The company's employee list: one person from a form, or many from a CSV file.

Everything staff type is checked here before it is kept: an employee ID, a name, and a phone
number that becomes ``+91`` and 10 digits. The phone number is how Suno recognises a caller, so
the same number can never belong to two employees.
"""

import csv
import io
from datetime import date, datetime

from pydantic import BaseModel, Field, ValidationError

from arzi.calls.phone import normalize_caller
from arzi.company.models import Employee
from arzi.core.exceptions import ArziError

MAX_ROWS = 2000  # one CSV file
COLUMNS = ("employee_id", "name", "phone", "role", "site", "address", "joined")


class BadEmployeeError(ArziError):
    """What staff typed for an employee cannot be kept. The message is shown to them."""


class EmployeeIn(BaseModel):
    """An employee as staff give it: in a form, or one row of a CSV file."""

    employee_id: str = Field(default="", max_length=40)
    name: str = Field(default="", max_length=120)
    phone: str = Field(default="", max_length=20)
    role: str = Field(default="", max_length=80)
    site: str = Field(default="", max_length=120)
    address: str = Field(default="", max_length=160)
    joined: str = Field(default="", max_length=20)  # YYYY-MM-DD, or empty


def make_employee(given: EmployeeIn, now: datetime) -> Employee:
    """The employee to keep, or ``BadEmployeeError`` saying what to fix."""
    employee_id = " ".join(given.employee_id.split()).upper()
    name = " ".join(given.name.split())
    if not employee_id:
        raise BadEmployeeError("Add the employee ID.")
    if not name:
        raise BadEmployeeError("Add the employee's name.")
    phone = normalize_caller(given.phone)
    if phone is None:
        raise BadEmployeeError("Add a 10-digit mobile number.")
    joined: date | None = None
    if given.joined.strip():
        try:
            joined = date.fromisoformat(given.joined.strip())
        except ValueError as exc:
            raise BadEmployeeError("Write the joining date as YYYY-MM-DD.") from exc
        if joined > now.date():
            raise BadEmployeeError("The joining date can't be in the future.")
    return Employee(
        employee_id=employee_id,
        name=name,
        phone=phone,
        role=" ".join(given.role.split()),
        site=" ".join(given.site.split()),
        address=" ".join(given.address.split()),
        joined=joined,
        added_at=now,
    )


def read_csv(text: str, now: datetime) -> tuple[list[Employee], list[str]]:
    """The employees in a CSV file, and a line for each row that could not be read.

    The first row names the columns (``employee_id,name,phone,role,site,address,joined``, in any
    order; the last four may be left out).
    """
    rows = list(csv.DictReader(io.StringIO(text.lstrip("﻿"))))
    if not rows:
        raise BadEmployeeError("The file has no employees in it.")
    header = {(k or "").strip().lower() for k in rows[0]}
    missing = [c for c in ("employee_id", "name", "phone") if c not in header]
    if missing:
        raise BadEmployeeError(
            "The first row must name the columns: employee_id, name, phone, role, site, address, "
            "joined."
        )
    if len(rows) > MAX_ROWS:
        raise BadEmployeeError(f"Upload at most {MAX_ROWS} employees at a time.")
    found: list[Employee] = []
    problems: list[str] = []
    for n, row in enumerate(rows, start=2):  # row 1 is the header
        clean = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items() if k}
        try:
            found.append(make_employee(EmployeeIn(**{c: clean.get(c, "") for c in COLUMNS}), now))
        except (BadEmployeeError, ValidationError) as exc:
            said = str(exc) if isinstance(exc, BadEmployeeError) else "A value is too long."
            problems.append(f"Row {n}: {said}")
    return found, problems
