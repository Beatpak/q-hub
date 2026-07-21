import datetime
import uuid

from sqlalchemy import ForeignKey, Text, String, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db import Base


class AutomationScript(Base):
    __tablename__ = "automation_scripts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    test_case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("test_cases.id", ondelete="CASCADE"))
    framework: Mapped[str] = mapped_column(String(50))  # playwright-pytest | maestro
    file_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    code: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | ready
    generated_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=datetime.datetime.utcnow)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("app_users.id"), nullable=True)

    test_case: Mapped["TestCase"] = relationship(back_populates="scripts")
