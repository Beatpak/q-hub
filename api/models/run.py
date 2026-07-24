import datetime
import uuid

from sqlalchemy import ForeignKey, Text, Integer, String, DateTime
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db import Base


class RunConfig(Base):
    __tablename__ = "run_configs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255))
    base_url: Mapped[str] = mapped_column(String(1024))
    env_vars: Mapped[dict] = mapped_column(JSONB, default=dict)
    framework: Mapped[str] = mapped_column(String(50))  # playwright-pytest | maestro
    executor: Mapped[str] = mapped_column(String(20), default="local", server_default="local")  # local | jenkins
    jenkins_job_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("app_users.id"), nullable=True)


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    config_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("run_configs.id"))
    scope: Mapped[dict] = mapped_column(JSONB, default=dict)  # {"set_ids": [...], "test_case_ids": [...], "tags": [...]}
    trigger_type: Mapped[str] = mapped_column(String(20), default="manual")  # manual | scheduled
    jenkins_build_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    jenkins_queue_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued|running|passed|failed|error
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    triggered_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("app_users.id"), nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=datetime.datetime.utcnow)

    config: Mapped["RunConfig"] = relationship()
    results: Mapped[list["RunResult"]] = relationship(back_populates="run", cascade="all, delete-orphan")


class RunResult(Base):
    __tablename__ = "run_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"))
    test_case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("test_cases.id"))
    status: Mapped[str] = mapped_column(String(20))  # pass | fail | skip
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_log: Mapped[str | None] = mapped_column(Text, nullable=True)
    screenshot_path: Mapped[str | None] = mapped_column(String(512), nullable=True)

    run: Mapped["Run"] = relationship(back_populates="results")
    test_case: Mapped["TestCase"] = relationship()
