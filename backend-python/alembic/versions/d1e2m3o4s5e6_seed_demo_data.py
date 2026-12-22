"""seed_demo_data

Revision ID: d1e2m3o4s5e6
Revises: ca182b79a411
Create Date: 2026-12-22 10:25:00.000000
"""

from __future__ import annotations

import os
from typing import Sequence, Union

from alembic import op

from backend_python.services.demo_seed import reset_and_seed_demo_data, seed_demo_data

revision: str = "d1e2m3o4s5e6"
down_revision: Union[str, Sequence[str], None] = "ca182b79a411"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _is_demo_mode() -> bool:
    return os.getenv("DEMO_MODE", "false").lower() == "true"


def upgrade() -> None:
    if not _is_demo_mode():
        return
    conn = op.get_bind()
    seed_demo_data(conn)


def downgrade() -> None:
    if not _is_demo_mode():
        return
    conn = op.get_bind()
    reset_and_seed_demo_data(conn)
