import datetime
import uuid

from sqlalchemy import Date, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from db import Base


class CoverageSnapshot(Base):
    __tablename__ = "coverage_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    snapshot_date: Mapped[datetime.date] = mapped_column(Date)
    depth1: Mapped[str] = mapped_column(String(255))
    total_tc: Mapped[int] = mapped_column(Integer, default=0)
    automated_tc: Mapped[int] = mapped_column(Integer, default=0)
    passed_tc: Mapped[int] = mapped_column(Integer, default=0)
    failed_tc: Mapped[int] = mapped_column(Integer, default=0)
