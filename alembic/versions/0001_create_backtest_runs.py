"""create backtest runs table

Revision ID: 0001_create_backtest_runs
Revises:
Create Date: 2026-04-20 00:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0001_create_backtest_runs"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 与 SqlAlchemy create_all 并存：库中可能已有表但 alembic_version 未记录，需幂等
    op.create_table(
        "backtest_runs",
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("total_return", sa.Float(), nullable=False),
        sa.Column("annual_return", sa.Float(), nullable=False),
        sa.Column("max_drawdown", sa.Float(), nullable=False),
        sa.Column("sharpe", sa.Float(), nullable=False),
        sa.Column("equity_curve_json", sa.Text(), nullable=False),
        sa.Column("trades_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("run_id"),
        if_not_exists=True,
    )
    op.create_index(
        "ix_backtest_runs_symbol",
        "backtest_runs",
        ["symbol"],
        unique=False,
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index("ix_backtest_runs_symbol", table_name="backtest_runs")
    op.drop_table("backtest_runs")
