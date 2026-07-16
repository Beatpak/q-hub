import datetime
import uuid

from sqlalchemy import ForeignKey, Text, Boolean, Integer, String, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db import Base


class TestCaseSet(Base):
    __tablename__ = "test_case_sets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255))
    source_figma_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    filename: Mapped[str] = mapped_column(String(255))
    uploaded_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=datetime.datetime.utcnow)

    test_cases: Mapped[list["TestCase"]] = relationship(back_populates="test_case_set", cascade="all, delete-orphan")


class TestCase(Base):
    __tablename__ = "test_cases"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    set_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("test_case_sets.id", ondelete="CASCADE"))
    no: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(255))
    depth1: Mapped[str | None] = mapped_column(String(255), nullable=True)
    depth2: Mapped[str | None] = mapped_column(String(255), nullable=True)
    depth3: Mapped[str | None] = mapped_column(String(255), nullable=True)
    precondition: Mapped[str | None] = mapped_column(Text, nullable=True)
    steps: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_automated: Mapped[bool] = mapped_column(Boolean, default=False)
    framework: Mapped[str | None] = mapped_column(String(50), nullable=True)

    test_case_set: Mapped["TestCaseSet"] = relationship(back_populates="test_cases")
    scripts: Mapped[list["AutomationScript"]] = relationship(back_populates="test_case", cascade="all, delete-orphan")
