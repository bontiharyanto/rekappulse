from __future__ import annotations

from typing import Optional

import uuid
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Numeric, String, Text, Time, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    AssignmentStatus,
    DayStatus,
    ReportStatus,
    TaskType,
    assignment_status_enum,
    day_status_enum,
    report_status_enum,
    task_type_enum,
)


class MonthlyReport(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "monthly_reports"
    __table_args__ = (UniqueConstraint("user_id", "period_id", name="uq_monthly_reports_user_period"),)

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    period_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("reporting_periods.id"),
        nullable=False,
    )
    status: Mapped[ReportStatus] = mapped_column(
        report_status_enum,
        nullable=False,
        default=ReportStatus.DRAFT,
        server_default=ReportStatus.DRAFT.value,
    )
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    locked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    user: Mapped["User"] = relationship(back_populates="monthly_reports", lazy="raise")
    period: Mapped["ReportingPeriod"] = relationship(back_populates="reports", lazy="raise")
    assignments: Mapped[list["ReportAssignment"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="raise",
    )
    daily_logs: Mapped[list["DailyLog"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="raise",
    )
    flags: Mapped[list["ReconciliationFlag"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="raise",
    )
    approval_logs: Mapped[list["ApprovalLog"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="raise",
    )


class ReportAssignment(UUIDPrimaryKeyMixin, Base):
    """Task row on the assignment sheet. team_members_json keys are DD, AD, and M.

    schedule_matrix_json stores phase cells for month offsets -1, 0, and +1,
    each with weeks M1–M4. Submission requires the report's weight_pct values to sum to 100.
    """

    __tablename__ = "report_assignments"
    __table_args__ = (CheckConstraint("weight_pct >= 0 AND weight_pct <= 100", name="ck_report_assignments_weight_pct"),)

    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("monthly_reports.id", ondelete="CASCADE"),
        nullable=False,
    )
    task_name: Mapped[str] = mapped_column(String(255), nullable=False)
    task_type: Mapped[TaskType] = mapped_column(task_type_enum, nullable=False)
    status_code: Mapped[AssignmentStatus] = mapped_column(assignment_status_enum, nullable=False)
    team_members_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    schedule_matrix_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    weight_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    activity_log: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    issue_resolution: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    pending_issue_plan: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")

    report: Mapped[MonthlyReport] = relationship(back_populates="assignments", lazy="raise")


class DailyLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "daily_logs"
    __table_args__ = (
        UniqueConstraint("report_id", "log_date", name="uq_daily_logs_report_date"),
        CheckConstraint("overtime_hours >= 0", name="ck_daily_logs_overtime_hours"),
    )

    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("monthly_reports.id", ondelete="CASCADE"),
        nullable=False,
    )
    log_date: Mapped[date] = mapped_column(Date, nullable=False)
    day_status: Mapped[DayStatus] = mapped_column(day_status_enum, nullable=False)
    clock_in: Mapped[Optional[time]] = mapped_column(Time)
    clock_out: Mapped[Optional[time]] = mapped_column(Time)
    overtime_start: Mapped[Optional[time]] = mapped_column(Time)
    overtime_hours: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=0, server_default="0")
    daily_activity_notes: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")

    report: Mapped[MonthlyReport] = relationship(back_populates="daily_logs", lazy="raise")
    flags: Mapped[list["ReconciliationFlag"]] = relationship(
        back_populates="daily_log",
        passive_deletes=True,
        lazy="raise",
    )
