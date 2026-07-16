"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-07-15

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "test_case_sets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("source_figma_url", sa.String(1024), nullable=True),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("uploaded_by", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "test_cases",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("set_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("test_case_sets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("no", sa.Integer, nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("depth1", sa.String(255), nullable=True),
        sa.Column("depth2", sa.String(255), nullable=True),
        sa.Column("depth3", sa.String(255), nullable=True),
        sa.Column("precondition", sa.Text, nullable=True),
        sa.Column("steps", sa.Text, nullable=True),
        sa.Column("expected", sa.Text, nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("is_automated", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("framework", sa.String(50), nullable=True),
    )
    op.create_index("ix_test_cases_set_id", "test_cases", ["set_id"])
    op.create_index("ix_test_cases_depth1", "test_cases", ["depth1"])

    op.create_table(
        "automation_scripts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("test_case_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("test_cases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("framework", sa.String(50), nullable=False),
        sa.Column("file_path", sa.String(512), nullable=True),
        sa.Column("code", sa.Text, nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_automation_scripts_test_case_id", "automation_scripts", ["test_case_id"])

    op.create_table(
        "run_configs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("base_url", sa.String(1024), nullable=False),
        sa.Column("env_vars", postgresql.JSONB, nullable=False, server_default="{}"),
        sa.Column("framework", sa.String(50), nullable=False),
        sa.Column("jenkins_job_name", sa.String(255), nullable=False),
    )

    op.create_table(
        "runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("config_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("run_configs.id"), nullable=False),
        sa.Column("scope", postgresql.JSONB, nullable=False, server_default="{}"),
        sa.Column("trigger_type", sa.String(20), nullable=False, server_default="manual"),
        sa.Column("jenkins_build_number", sa.Integer, nullable=True),
        sa.Column("jenkins_queue_id", sa.Integer, nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("triggered_by", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_runs_config_id", "runs", ["config_id"])
    op.create_index("ix_runs_status", "runs", ["status"])

    op.create_table(
        "run_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("test_case_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("test_cases.id"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("duration_ms", sa.Integer, nullable=True),
        sa.Column("error_log", sa.Text, nullable=True),
        sa.Column("screenshot_path", sa.String(512), nullable=True),
    )
    op.create_index("ix_run_results_run_id", "run_results", ["run_id"])

    op.create_table(
        "schedules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("cron", sa.String(100), nullable=False),
        sa.Column("config_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("run_configs.id"), nullable=False),
        sa.Column("scope", postgresql.JSONB, nullable=False, server_default="{}"),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.true()),
    )

    op.create_table(
        "coverage_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("snapshot_date", sa.Date, nullable=False),
        sa.Column("depth1", sa.String(255), nullable=False),
        sa.Column("total_tc", sa.Integer, nullable=False, server_default="0"),
        sa.Column("automated_tc", sa.Integer, nullable=False, server_default="0"),
        sa.Column("passed_tc", sa.Integer, nullable=False, server_default="0"),
        sa.Column("failed_tc", sa.Integer, nullable=False, server_default="0"),
    )
    op.create_index("ix_coverage_snapshots_date_depth1", "coverage_snapshots", ["snapshot_date", "depth1"])


def downgrade() -> None:
    op.drop_table("coverage_snapshots")
    op.drop_table("schedules")
    op.drop_table("run_results")
    op.drop_table("runs")
    op.drop_table("run_configs")
    op.drop_table("automation_scripts")
    op.drop_table("test_cases")
    op.drop_table("test_case_sets")
