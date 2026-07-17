"""nested tc folders

Revision ID: 0003
Revises: 0002
Create Date: 2026-07-17

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "tc_folders",
        sa.Column(
            "parent_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tc_folders.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.create_index("ix_tc_folders_parent_id", "tc_folders", ["parent_id"])
    # 이름 유일성은 전역이 아니라 같은 부모 안에서만 검사한다 (앱 레벨)
    op.drop_constraint("tc_folders_name_key", "tc_folders", type_="unique")


def downgrade() -> None:
    op.create_unique_constraint("tc_folders_name_key", "tc_folders", ["name"])
    op.drop_index("ix_tc_folders_parent_id", table_name="tc_folders")
    op.drop_column("tc_folders", "parent_id")
