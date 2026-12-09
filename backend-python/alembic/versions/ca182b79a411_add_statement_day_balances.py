"""add lazy statement day balances

Revision ID: ca182b79a411
Revises: b487a7bed597
Create Date: 2026-12-08 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "ca182b79a411"
down_revision: str | Sequence[str] | None = "b487a7bed597"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "statement_day_balances",
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("statement_date", sa.Date(), nullable=False),
        sa.Column("closing_balance", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("account_id", "statement_date"),
    )
    op.create_index(
        "idx_transactions_from_account_occurred_at",
        "transactions",
        ["from_account_id", "occurred_at"],
    )
    op.create_index(
        "idx_transactions_to_account_occurred_at",
        "transactions",
        ["to_account_id", "occurred_at"],
    )


def downgrade() -> None:
    op.drop_index("idx_transactions_to_account_occurred_at", table_name="transactions")
    op.drop_index(
        "idx_transactions_from_account_occurred_at", table_name="transactions"
    )
    op.drop_table("statement_day_balances")
