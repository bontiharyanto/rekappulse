from datetime import date

from sqlalchemy import CheckConstraint, Date, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import PeriodStatus, period_status_enum


class ReportingPeriod(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A payroll-style window such as 10 September–9 Oktober, plus configured holidays."""

    __tablename__ = "reporting_periods"
    __table_args__ = (CheckConstraint("end_date >= start_date", name="ck_reporting_periods_date_range"),)

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[PeriodStatus] = mapped_column(
        period_status_enum,
        nullable=False,
        default=PeriodStatus.OPEN,
        server_default=PeriodStatus.OPEN.value,
    )
    holidays_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list, server_default="[]")

    reports: Mapped[list["MonthlyReport"]] = relationship(back_populates="period", lazy="raise")
    batches: Mapped[list["UploadedExcelBatch"]] = relationship(back_populates="period", lazy="raise")
