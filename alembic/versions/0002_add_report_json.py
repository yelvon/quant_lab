"""add report_json to backtest_runs

Revision ID: 0002_add_report_json
Revises: 0001_create_backtest_runs
Create Date: 2026-04-20
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_add_report_json"
down_revision: Union[str, Sequence[str], None] = "0001_create_backtest_runs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    cols = {c["name"] for c in insp.get_columns("backtest_runs")}
    if "report_json" not in cols:
        op.add_column("backtest_runs", sa.Column("report_json", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("backtest_runs", "report_json")
