"""authentication, creator audit and durable TC generation jobs

Revision ID: 0004
Revises: 0003
Create Date: 2026-07-21
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

APP_TABLES = (
    "app_users",
    "tc_folders",
    "test_case_sets",
    "test_cases",
    "automation_scripts",
    "run_configs",
    "runs",
    "run_results",
    "schedules",
    "coverage_snapshots",
    "tc_generation_jobs",
)


def upgrade() -> None:
    op.create_table(
        "app_users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column("avatar_url", sa.String(1024), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_app_users_email", "app_users", ["email"])

    for table in ("tc_folders", "test_case_sets", "automation_scripts", "run_configs", "runs", "schedules"):
        op.add_column(table, sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True))
        op.create_foreign_key(f"fk_{table}_created_by", table, "app_users", ["created_by_id"], ["id"])

    op.create_table(
        "tc_generation_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("requester_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("app_users.id"), nullable=False),
        sa.Column("feature_name", sa.String(255), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="running"),
        sa.Column("error", sa.Text, nullable=True),
        sa.Column("set_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("test_case_sets.id", ondelete="SET NULL"), nullable=True),
        sa.Column("test_case_count", sa.Integer, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_tc_generation_jobs_requester_user_id", "tc_generation_jobs", ["requester_user_id"])
    op.create_index("ix_tc_generation_jobs_status", "tc_generation_jobs", ["status"])
    op.create_index(
        "uq_tc_generation_jobs_active_requester",
        "tc_generation_jobs",
        ["requester_user_id"],
        unique=True,
        postgresql_where=sa.text("status = 'running'"),
    )

    for table in APP_TABLES:
        op.execute(sa.text(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY'))


def downgrade() -> None:
    for table in APP_TABLES:
        op.execute(sa.text(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY'))
    op.drop_index("uq_tc_generation_jobs_active_requester", table_name="tc_generation_jobs")
    op.drop_table("tc_generation_jobs")
    for table in ("schedules", "runs", "run_configs", "automation_scripts", "test_case_sets", "tc_folders"):
        op.drop_constraint(f"fk_{table}_created_by", table, type_="foreignkey")
        op.drop_column(table, "created_by_id")
    op.drop_table("app_users")
