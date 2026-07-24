"""local executor: run_configs.executor, nullable jenkins_job_name, runs.error_message

Revision ID: 0005
Revises: 0004
Create Date: 2026-07-24
"""
from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "run_configs",
        sa.Column("executor", sa.String(20), nullable=False, server_default="local"),
    )
    op.alter_column(
        "run_configs",
        "jenkins_job_name",
        existing_type=sa.String(255),
        nullable=True,
    )
    op.add_column("runs", sa.Column("error_message", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("runs", "error_message")
    op.execute("UPDATE run_configs SET jenkins_job_name = '' WHERE jenkins_job_name IS NULL")
    op.alter_column(
        "run_configs",
        "jenkins_job_name",
        existing_type=sa.String(255),
        nullable=False,
    )
    op.drop_column("run_configs", "executor")
