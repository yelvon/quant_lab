"""sync_bar_days bar_source adj_type

Revision ID: 0003_sync_bar_metadata
Revises: 0002_add_report_json
Create Date: 2026-04-23
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_sync_bar_metadata"
down_revision: Union[str, Sequence[str], None] = "0002_add_report_json"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    if not insp.has_table("sync_bar_days"):
        return
    cols = {c["name"] for c in insp.get_columns("sync_bar_days")}
    if "bar_source" not in cols:
        op.add_column("sync_bar_days", sa.Column("bar_source", sa.String(64), nullable=True))
    if "adj_type" not in cols:
        op.add_column("sync_bar_days", sa.Column("adj_type", sa.String(32), nullable=True))
    op.execute(
        sa.text(
            "UPDATE sync_bar_days SET bar_source = 'legacy' WHERE bar_source IS NULL"
        )
    )
    op.execute(
        sa.text("UPDATE sync_bar_days SET adj_type = 'unknown' WHERE adj_type IS NULL")
    )


def downgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    if not insp.has_table("sync_bar_days"):
        return
    cols = {c["name"] for c in insp.get_columns("sync_bar_days")}
    if "adj_type" in cols:
        op.drop_column("sync_bar_days", "adj_type")
    if "bar_source" in cols:
        op.drop_column("sync_bar_days", "bar_source")
