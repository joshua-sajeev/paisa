"""Dynamic demo data seeding service modeled on Bruno reference flows."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

IST = timezone(timedelta(hours=5, minutes=30))


@dataclass(frozen=True)
class DemoAccountSpec:
    id: uuid.UUID
    name: str
    icon_key: str
    is_primary: bool


@dataclass(frozen=True)
class DemoJarSpec:
    id: uuid.UUID
    name: str
    icon_key: str
    allocation_type: str
    allocation_value: int
    rollover: bool = True


@dataclass(frozen=True)
class DemoTransactionSpec:
    id: uuid.UUID
    name: str
    type: str
    category: str
    amount: int
    occurred_at: datetime
    from_account_id: uuid.UUID | None = None
    to_account_id: uuid.UUID | None = None
    jar_id: uuid.UUID | None = None
    is_master_income: bool = False


@dataclass(frozen=True)
class DemoAllocationSpec:
    id: uuid.UUID
    transaction_id: uuid.UUID
    jar_id: uuid.UUID
    allocation_type: str
    amount: int


@dataclass(frozen=True)
class DemoTemplateSpec:
    id: uuid.UUID
    name: str
    type: str
    category: str
    from_account_id: uuid.UUID | None = None
    to_account_id: uuid.UUID | None = None
    jar_id: uuid.UUID | None = None
    amount: int | None = None


@dataclass(frozen=True)
class DemoPlan:
    accounts: list[DemoAccountSpec]
    jars: list[DemoJarSpec]
    transactions: list[DemoTransactionSpec]
    allocations: list[DemoAllocationSpec]
    templates: list[DemoTemplateSpec]
    account_balances: dict[uuid.UUID, int]
    jar_balances: dict[uuid.UUID, int]


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _prev_month_start(d: date) -> date:
    return (_month_start(d) - timedelta(days=1)).replace(day=1)


def _dt(d: date, hour: int, minute: int) -> datetime:
    return datetime.combine(d, time(hour=hour, minute=minute), tzinfo=IST)


def _allocate_income(
    txn_id: uuid.UUID,
    amount: int,
    jars: list[DemoJarSpec],
) -> list[DemoAllocationSpec]:
    allocations: list[DemoAllocationSpec] = []
    allocated = 0
    remainder_jar: DemoJarSpec | None = None
    for jar in jars:
        if jar.allocation_type == "remainder":
            remainder_jar = jar
            continue
        part = (amount * jar.allocation_value) // 100
        allocated += part
        allocations.append(
            DemoAllocationSpec(
                id=uuid.uuid4(),
                transaction_id=txn_id,
                jar_id=jar.id,
                allocation_type=jar.allocation_type,
                amount=part,
            )
        )
    if remainder_jar is not None:
        allocations.append(
            DemoAllocationSpec(
                id=uuid.uuid4(),
                transaction_id=txn_id,
                jar_id=remainder_jar.id,
                allocation_type="remainder",
                amount=max(0, amount - allocated),
            )
        )
    return allocations


def build_demo_plan(today: date | None = None) -> DemoPlan:
    """Build a 3-month dynamic demo plan up to yesterday (today - 1 day)."""
    ref_today = today or datetime.now(IST).date()
    cutoff = ref_today - timedelta(days=1)

    m0 = _month_start(ref_today)
    m1 = _prev_month_start(m0)
    m2 = _prev_month_start(m1)

    hdfc = DemoAccountSpec(uuid.uuid4(), "HDFC Bank", "bank", True)
    sbi = DemoAccountSpec(uuid.uuid4(), "SBI", "bank", False)
    fbi = DemoAccountSpec(uuid.uuid4(), "Federal Bank", "bank", False)
    wallet = DemoAccountSpec(uuid.uuid4(), "Cash Wallet", "wallet", False)
    accounts = [hdfc, sbi, fbi, wallet]

    necessities = DemoJarSpec(uuid.uuid4(), "Necessities", "home", "remainder", 0, True)
    giving = DemoJarSpec(uuid.uuid4(), "Giving", "heart", "percentage", 10, True)
    leisure = DemoJarSpec(uuid.uuid4(), "Leisure", "sparkles", "percentage", 15, True)
    investment = DemoJarSpec(
        uuid.uuid4(), "Investment", "trending-up", "percentage", 25, True
    )
    jars = [necessities, giving, leisure, investment]

    account_balances: dict[uuid.UUID, int] = {a.id: 0 for a in accounts}
    jar_balances: dict[uuid.UUID, int] = {j.id: 0 for j in jars}
    transactions: list[DemoTransactionSpec] = []
    allocations: list[DemoAllocationSpec] = []

    def try_add(spec: DemoTransactionSpec) -> None:
        if spec.occurred_at.astimezone(IST).date() > cutoff:
            return
        if spec.type == "income" and spec.to_account_id is not None:
            account_balances[spec.to_account_id] += spec.amount
            if spec.is_master_income:
                new_allocs = _allocate_income(spec.id, spec.amount, jars)
                allocations.extend(new_allocs)
                for alloc in new_allocs:
                    jar_balances[alloc.jar_id] += alloc.amount
        elif spec.type == "expense" and spec.from_account_id is not None:
            if account_balances[spec.from_account_id] < spec.amount:
                return
            if spec.jar_id is not None and jar_balances[spec.jar_id] < spec.amount:
                return
            account_balances[spec.from_account_id] -= spec.amount
            if spec.jar_id is not None:
                jar_balances[spec.jar_id] -= spec.amount
        elif (
            spec.type == "transfer"
            and spec.from_account_id is not None
            and spec.to_account_id is not None
        ):
            if account_balances[spec.from_account_id] < spec.amount:
                return
            account_balances[spec.from_account_id] -= spec.amount
            account_balances[spec.to_account_id] += spec.amount
        transactions.append(spec)

    # Month -2 (sparse)
    m2_label = m2.strftime("%b")
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            f"Salary ({m2_label})",
            "income",
            "other",
            2500000,
            _dt(m2, 9, 0),
            to_account_id=hdfc.id,
            is_master_income=True,
        )
    )
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            "Rent",
            "expense",
            "housing",
            800000,
            _dt(m2 + timedelta(days=2), 11, 0),
            from_account_id=hdfc.id,
            jar_id=necessities.id,
        )
    )
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            "Groceries",
            "expense",
            "groceries",
            250000,
            _dt(m2 + timedelta(days=6), 18, 30),
            from_account_id=hdfc.id,
            jar_id=necessities.id,
        )
    )
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            "Church Donation",
            "expense",
            "donation",
            150000,
            _dt(m2 + timedelta(days=9), 10, 15),
            from_account_id=hdfc.id,
            jar_id=giving.id,
        )
    )
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            "Uber & Weekend",
            "expense",
            "transport",
            120000,
            _dt(m2 + timedelta(days=14), 19, 45),
            from_account_id=hdfc.id,
            jar_id=leisure.id,
        )
    )
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            "SIP Investment",
            "expense",
            "investment",
            500000,
            _dt(m2 + timedelta(days=19), 9, 30),
            from_account_id=hdfc.id,
            jar_id=investment.id,
        )
    )

    # Month -1 (sparse)
    m1_label = m1.strftime("%b")
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            f"Salary ({m1_label})",
            "income",
            "other",
            2500000,
            _dt(m1, 9, 0),
            to_account_id=hdfc.id,
            is_master_income=True,
        )
    )
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            "Transfer to SBI",
            "transfer",
            "transfer",
            200000,
            _dt(m1 + timedelta(days=1), 11, 15),
            from_account_id=hdfc.id,
            to_account_id=sbi.id,
        )
    )
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            "Transfer to Federal Bank",
            "transfer",
            "transfer",
            150000,
            _dt(m1 + timedelta(days=1), 11, 30),
            from_account_id=hdfc.id,
            to_account_id=fbi.id,
        )
    )
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            "Rent",
            "expense",
            "housing",
            800000,
            _dt(m1 + timedelta(days=2), 11, 0),
            from_account_id=hdfc.id,
            jar_id=necessities.id,
        )
    )
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            "BMTC & Medicine",
            "expense",
            "health",
            180000,
            _dt(m1 + timedelta(days=7), 14, 20),
            from_account_id=hdfc.id,
            jar_id=necessities.id,
        )
    )
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            "Giving Donation",
            "expense",
            "donation",
            150000,
            _dt(m1 + timedelta(days=11), 10, 0),
            from_account_id=hdfc.id,
            jar_id=giving.id,
        )
    )
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            "Movie & Dinner",
            "expense",
            "entertainment",
            160000,
            _dt(m1 + timedelta(days=17), 20, 15),
            from_account_id=hdfc.id,
            jar_id=leisure.id,
        )
    )
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            "SIP Investment",
            "expense",
            "investment",
            500000,
            _dt(m1 + timedelta(days=21), 9, 30),
            from_account_id=hdfc.id,
            jar_id=investment.id,
        )
    )

    # Month 0 (current month up to yesterday, with multiple intra-day txns)
    m0_label = m0.strftime("%b")
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            f"Salary ({m0_label})",
            "income",
            "other",
            2500000,
            _dt(m0, 9, 0),
            to_account_id=hdfc.id,
            is_master_income=True,
        )
    )
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            "ATM Withdrawal to Wallet",
            "transfer",
            "transfer",
            300000,
            _dt(m0 + timedelta(days=1), 10, 30),
            from_account_id=hdfc.id,
            to_account_id=wallet.id,
        )
    )
    try_add(
        DemoTransactionSpec(
            uuid.uuid4(),
            "Rent",
            "expense",
            "housing",
            800000,
            _dt(m0 + timedelta(days=2), 11, 0),
            from_account_id=hdfc.id,
            jar_id=necessities.id,
        )
    )

    m0_schedule: list[
        tuple[int, int, int, str, str, str, int, uuid.UUID, uuid.UUID]
    ] = [
        (3, 8, 30, "Tea & Coffee", "expense", "food", 12000, wallet.id, leisure.id),
        (
            3,
            19,
            15,
            "Groceries & Milk",
            "expense",
            "groceries",
            45000,
            wallet.id,
            necessities.id,
        ),
        (5, 9, 45, "Uber Ride", "expense", "transport", 28000, hdfc.id, leisure.id),
        (5, 13, 20, "Lunch", "expense", "food", 35000, wallet.id, leisure.id),
        (5, 20, 40, "Medicine", "expense", "health", 42000, hdfc.id, necessities.id),
        (
            7,
            10,
            15,
            "Church Donation",
            "expense",
            "donation",
            150000,
            hdfc.id,
            giving.id,
        ),
        (
            10,
            9,
            30,
            "SIP Investment",
            "expense",
            "investment",
            500000,
            hdfc.id,
            investment.id,
        ),
        (12, 8, 45, "Morning Coffee", "expense", "food", 15000, wallet.id, leisure.id),
        (
            12,
            18,
            30,
            "Supermarket",
            "expense",
            "groceries",
            120000,
            hdfc.id,
            necessities.id,
        ),
        (
            15,
            13,
            10,
            "Auto & Metro",
            "expense",
            "transport",
            18000,
            wallet.id,
            necessities.id,
        ),
        (
            15,
            20,
            30,
            "Dinner Out",
            "expense",
            "entertainment",
            95000,
            hdfc.id,
            leisure.id,
        ),
        (18, 11, 0, "Pharmacy", "expense", "health", 32000, hdfc.id, necessities.id),
        (21, 17, 45, "Snacks & Tea", "expense", "food", 14000, wallet.id, leisure.id),
        (
            24,
            19,
            0,
            "Fresh Produce",
            "expense",
            "groceries",
            65000,
            wallet.id,
            necessities.id,
        ),
    ]
    for day_offset, hr, mn, name, ttype, cat, amt, acc_id, jar_id in m0_schedule:
        try_add(
            DemoTransactionSpec(
                uuid.uuid4(),
                name,
                ttype,
                cat,
                amt,
                _dt(m0 + timedelta(days=day_offset), hr, mn),
                from_account_id=acc_id,
                jar_id=jar_id,
            )
        )

    templates = [
        DemoTemplateSpec(
            id=uuid.uuid4(),
            name="Morning Coffee",
            type="expense",
            category="food",
            from_account_id=wallet.id,
            jar_id=leisure.id,
            amount=150,
        ),
        DemoTemplateSpec(
            id=uuid.uuid4(),
            name="Metro Commute",
            type="expense",
            category="transport",
            from_account_id=hdfc.id,
            jar_id=necessities.id,
            amount=60,
        ),
        DemoTemplateSpec(
            id=uuid.uuid4(),
            name="Weekly Groceries",
            type="expense",
            category="groceries",
            from_account_id=hdfc.id,
            jar_id=necessities.id,
            amount=2500,
        ),
        DemoTemplateSpec(
            id=uuid.uuid4(),
            name="Monthly SIP",
            type="expense",
            category="investment",
            from_account_id=hdfc.id,
            jar_id=investment.id,
            amount=15000,
        ),
        DemoTemplateSpec(
            id=uuid.uuid4(),
            name="Wallet Top-up",
            type="transfer",
            category="transfer",
            from_account_id=hdfc.id,
            to_account_id=wallet.id,
            amount=2000,
        ),
    ]

    return DemoPlan(
        accounts=accounts,
        jars=jars,
        transactions=transactions,
        allocations=allocations,
        templates=templates,
        account_balances=account_balances,
        jar_balances=jar_balances,
    )


def seed_demo_data(conn: Connection, today: date | None = None) -> None:
    """Insert dynamic demo accounts, jars, transactions, and allocations."""
    plan = build_demo_plan(today=today)

    for acc in plan.accounts:
        conn.execute(
            text(
                """
                INSERT INTO accounts (id, name, icon_key, balance, is_primary, is_archived)
                VALUES (:id, :name, :icon_key, :balance, :is_primary, false)
                """
            ),
            {
                "id": acc.id,
                "name": acc.name,
                "icon_key": acc.icon_key,
                "balance": plan.account_balances[acc.id],
                "is_primary": acc.is_primary,
            },
        )

    for jar in plan.jars:
        conn.execute(
            text(
                """
                INSERT INTO jars (id, name, icon_key, allocation_type, allocation_value, is_archived, rollover)
                VALUES (:id, :name, :icon_key, :allocation_type, :allocation_value, false, :rollover)
                """
            ),
            {
                "id": jar.id,
                "name": jar.name,
                "icon_key": jar.icon_key,
                "allocation_type": jar.allocation_type,
                "allocation_value": jar.allocation_value,
                "rollover": jar.rollover,
            },
        )

    for txn in plan.transactions:
        conn.execute(
            text(
                """
                INSERT INTO transactions (
                    id, name, type, category, from_account_id, to_account_id,
                    jar_id, amount, occurred_at, is_master_income
                )
                VALUES (
                    :id, :name, :type, :category, :from_account_id, :to_account_id,
                    :jar_id, :amount, :occurred_at, :is_master_income
                )
                """
            ),
            {
                "id": txn.id,
                "name": txn.name,
                "type": txn.type,
                "category": txn.category,
                "from_account_id": txn.from_account_id,
                "to_account_id": txn.to_account_id,
                "jar_id": txn.jar_id,
                "amount": txn.amount,
                "occurred_at": txn.occurred_at,
                "is_master_income": txn.is_master_income,
            },
        )

    for alloc in plan.allocations:
        conn.execute(
            text(
                """
                INSERT INTO jar_allocations (id, transaction_id, jar_id, allocation_type, amount)
                VALUES (:id, :transaction_id, :jar_id, :allocation_type, :amount)
                """
            ),
            {
                "id": alloc.id,
                "transaction_id": alloc.transaction_id,
                "jar_id": alloc.jar_id,
                "allocation_type": alloc.allocation_type,
                "amount": alloc.amount,
            },
        )

    for tmpl in plan.templates:
        conn.execute(
            text(
                """
                INSERT INTO templates (
                    id, name, type, category, from_account_id, to_account_id,
                    jar_id, amount, is_archived
                )
                VALUES (
                    :id, :name, :type, :category, :from_account_id, :to_account_id,
                    :jar_id, :amount, false
                )
                """
            ),
            {
                "id": tmpl.id,
                "name": tmpl.name,
                "type": tmpl.type,
                "category": tmpl.category,
                "from_account_id": tmpl.from_account_id,
                "to_account_id": tmpl.to_account_id,
                "jar_id": tmpl.jar_id,
                "amount": tmpl.amount,
            },
        )


def reset_and_seed_demo_data(conn: Connection, today: date | None = None) -> None:
    """Clear existing demo data and re-seed dynamically."""
    conn.execute(text("DELETE FROM templates"))
    conn.execute(text("DELETE FROM jar_allocations"))
    conn.execute(text("DELETE FROM transactions"))
    conn.execute(text("DELETE FROM statement_day_balances"))
    conn.execute(text("DELETE FROM jars"))
    conn.execute(text("DELETE FROM accounts"))
    seed_demo_data(conn, today=today)


def is_demo_stale(conn: Connection, today: date | None = None) -> bool:
    """Return True if demo data is empty or from a different month than today."""
    ref_today = today or datetime.now(IST).date()
    row: Any = (
        conn.execute(text("SELECT MAX(occurred_at) AS max_dt FROM transactions"))
        .mappings()
        .first()
    )
    if row is None or row["max_dt"] is None:
        return True
    max_dt: datetime = row["max_dt"]
    max_date = max_dt.astimezone(IST).date()
    return (max_date.year, max_date.month) != (ref_today.year, ref_today.month)
