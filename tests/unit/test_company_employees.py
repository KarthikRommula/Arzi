"""The company's employee list: typed in, uploaded as a CSV file, and checked."""

from datetime import UTC, date, datetime

import pytest

from arzi.calls.store import MemoryCallStore
from arzi.company.desk import CompanyDesk
from arzi.company.employees import BadEmployeeError, EmployeeIn, make_employee, read_csv
from arzi.company.store import MemoryComplaintStore
from arzi.core.config import Settings

NOW = datetime(2026, 12, 12, tzinfo=UTC)


def desk() -> CompanyDesk:
    settings = Settings(_env_file=None)
    return CompanyDesk(settings, MemoryComplaintStore(), MemoryCallStore(), None, None)  # type: ignore[arg-type]


def test_an_employee_is_kept_tidy() -> None:
    e = make_employee(
        EmployeeIn(
            employee_id=" sc-1042 ",
            name="  Karthik   Rommula ",
            phone="98765 43210",
            joined="2024-03-01",
        ),
        NOW,
    )
    assert (e.employee_id, e.name, e.phone, e.joined) == (
        "SC-1042",
        "Karthik Rommula",
        "+919876543210",
        date(2024, 3, 1),
    )


@pytest.mark.parametrize(
    ("given", "said"),
    [
        ({"name": "A", "phone": "9876543210"}, "employee ID"),
        ({"employee_id": "1", "phone": "9876543210"}, "name"),
        ({"employee_id": "1", "name": "A", "phone": "12345"}, "mobile number"),
        ({"employee_id": "1", "name": "A", "phone": "9876543210", "joined": "1/3/24"}, "YYYY"),
        (
            {"employee_id": "1", "name": "A", "phone": "9876543210", "joined": "2030-01-01"},
            "future",
        ),
    ],
)
def test_what_is_missing_or_wrong_is_said(given: dict[str, str], said: str) -> None:
    with pytest.raises(BadEmployeeError, match=said):
        make_employee(EmployeeIn(**given), NOW)


def test_a_csv_file_is_read_row_by_row() -> None:
    text = (
        "﻿Employee_ID,Name,Phone,Role,Site,Joined\n"
        "SC-1,Asha,9876543210,Mason,Kukatpally,2023-05-01\n"
        "SC-2,,9876543211,,,\n"
        "SC-3,Ravi,9876543212,,,\n"
    )
    found, problems = read_csv(text, NOW)
    assert [e.employee_id for e in found] == ["SC-1", "SC-3"]
    assert problems == ["Row 3: Add the employee's name."]


def test_a_csv_file_without_the_columns_is_refused() -> None:
    with pytest.raises(BadEmployeeError, match="first row"):
        read_csv("id,who\n1,Asha\n", NOW)


async def test_one_number_belongs_to_one_employee() -> None:
    d = desk()
    await d.add_employee(EmployeeIn(employee_id="SC-1", name="Asha", phone="9876543210"))
    with pytest.raises(BadEmployeeError, match="Asha"):
        await d.add_employee(EmployeeIn(employee_id="SC-2", name="Ravi", phone="9876543210"))


async def test_the_same_id_replaces_the_employee() -> None:
    d = desk()
    await d.add_employee(EmployeeIn(employee_id="SC-1", name="Asha", phone="9876543210"))
    await d.add_employee(EmployeeIn(employee_id="SC-1", name="Asha K", phone="9876543210"))
    (e,) = await d.employees()
    assert e.name == "Asha K"


async def test_an_upload_keeps_the_good_rows_and_lists_the_rest() -> None:
    d = desk()
    kept, problems = await d.add_employees(
        "employee_id,name,phone\nSC-1,Asha,9876543210\nSC-2,Ravi,9876543210\nSC-3,Mina,98\n"
    )
    assert kept == 1
    assert problems == [
        "Row 4: Add a 10-digit mobile number.",
        "SC-2: That number is already Asha's.",
    ]
    assert await d.employee_for("+919876543210") is not None


async def test_an_employee_can_be_taken_off_the_list() -> None:
    d = desk()
    await d.add_employee(EmployeeIn(employee_id="SC-1", name="Asha", phone="9876543210"))
    await d.remove_employee("SC-1")
    assert await d.employees() == []


def test_the_csv_may_carry_where_they_live() -> None:
    (e,), _ = read_csv("employee_id,name,phone,address\nSC-1,Asha,9876543210,Miyapur\n", NOW)
    assert e.address == "Miyapur"
