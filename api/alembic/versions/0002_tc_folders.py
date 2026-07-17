"""tc folders

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-17

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tc_folders",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.add_column(
        "test_case_sets",
        sa.Column(
            "folder_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tc_folders.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_test_case_sets_folder_id", "test_case_sets", ["folder_id"])


def downgrade() -> None:
    op.drop_index("ix_test_case_sets_folder_id", table_name="test_case_sets")
    op.drop_column("test_case_sets", "folder_id")
    op.drop_table("tc_folders")
