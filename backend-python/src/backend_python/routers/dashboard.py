from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend_python.db.session import get_session
from backend_python.services.account import AccountService
from backend_python.services.jar import JarService
from backend_python.services.transaction import TransactionService

SessionDep = Annotated[Session, Depends(get_session)]

IST = timezone(timedelta(hours=5, minutes=30))

dashboard_router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _current_month_range(now: datetime) -> tuple[datetime, datetime]:
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if month_start.month == 12:
        next_month = month_start.replace(year=month_start.year + 1, month=1)
    else:
        next_month = month_start.replace(month=month_start.month + 1)
    return month_start, next_month


@dashboard_router.get("")
def get_dashboard(session: SessionDep) -> dict:
    now = datetime.now(IST)
    month_start, month_end = _current_month_range(now)

    accounts = AccountService(session).list_accounts(include_archived=False)
    total_balance = sum(acc.balance for acc in accounts)

    jars = JarService(session).list_jars(start=month_start, end=month_end)

    txn_service = TransactionService(session)
    month_txns = txn_service.list(
        limit=500,
        offset=0,
        from_date=month_start,
        to_date=month_end,
    ).transactions
    monthly_income = sum(t.amount for t in month_txns if t.type == "income")
    monthly_expense = sum(t.amount for t in month_txns if t.type == "expense")
    monthly_savings = monthly_income - monthly_expense
    monthly_savings_rate = (
        round((monthly_savings / monthly_income) * 100, 1) if monthly_income > 0 else 0.0
    )

    recent_txns = txn_service.list(limit=5, offset=0).transactions
    recent_payload = [
        {
            "id": str(t.id),
            "name": t.name,
            "occurred_at": t.occurred_at.isoformat(),
            "type": t.type,
            "amount": t.amount,
            "jar_name": t.jar_name,
            "account": t.account,
            "account_balance": t.account_balance,
            "category": t.category,
        }
        for t in recent_txns
    ]

    jars_payload = [
        {
            "id": str(jar.id),
            "name": jar.name,
            "icon_key": jar.icon_key,
            "allocation_type": jar.allocation_type,
            "allocation_value": jar.allocation_value,
            "carry_in": jar.carry_in,
            "allocated": jar.allocated_amount,
            "used": jar.used_amount,
            "available": jar.available_amount,
            "used_percentage": jar.used_percentage,
            "available_percentage": jar.available_percentage,
        }
        for jar in jars
    ]

    return {
        "summary": {
            "total_balance": total_balance,
            "monthly_income": monthly_income,
            "monthly_expense": monthly_expense,
            "monthly_savings": monthly_savings,
            "monthly_savings_rate": monthly_savings_rate,
        },
        "accounts": [
            {
                "id": str(acc.id),
                "name": acc.name,
                "icon_key": acc.icon_key,
                "balance": acc.balance,
                "is_primary": acc.is_primary,
            }
            for acc in accounts
        ],
        "jars": jars_payload,
        "goals": [],
        "recent_transactions": recent_payload,
    }
