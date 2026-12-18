"""Attendance totals used by the team dashboard, workbook, and PDF."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import DayStatus, FlagSeverity, PeriodStatus, ReportStatus, UserRole
from app.models.period import ReportingPeriod
from app.models.report import DailyLog, MonthlyReport, ReportAssignment
from app.models.user import User
from app.models.workflow import ReconciliationFlag


def _code(value) -> str:
    return value.value if hasattr(value, "value") else str(value)


def attendance_totals(logs) -> tuple[dict[str, int], Decimal]:
    counts = {status.value: 0 for status in DayStatus}
    overtime = Decimal("0")
    for log in logs:
        status = _code(log.day_status)
        if status in counts:
            counts[status] += 1
        overtime += Decimal(log.overtime_hours)
    return counts, overtime


@dataclass
class MemberSnapshot:
    report_id: UUID
    user_id: UUID
    employee_code: str
    full_name: str
    division: str
    job_title: str
    status: ReportStatus
    counts: dict[str, int]
    overtime_hours: Decimal
    open_critical: int
    open_warning: int
    days: list = field(default_factory=list)
    flags: list = field(default_factory=list)
    assignments: list = field(default_factory=list)


async def load_open_snapshots(db: AsyncSession, viewer: User) -> tuple[ReportingPeriod, list[MemberSnapshot]]:
    period = await db.scalar(
        select(ReportingPeriod).where(ReportingPeriod.status == PeriodStatus.OPEN).order_by(ReportingPeriod.start_date.desc())
    )
    if period is None:
        raise LookupError("Belum ada periode terbuka")
    stmt = (
        select(MonthlyReport, User)
        .join(User, MonthlyReport.user_id == User.id)
        .where(MonthlyReport.period_id == period.id)
        .order_by(User.full_name)
    )
    if viewer.role == UserRole.PERSONNEL:
        stmt = stmt.where(MonthlyReport.user_id == viewer.id)
    rows = (await db.execute(stmt)).all()
    report_ids = [report.id for report, _owner in rows]
    logs: list[DailyLog] = []
    flags: list[ReconciliationFlag] = []
    assignments: list[ReportAssignment] = []
    if report_ids:
        logs = list(
            await db.scalars(select(DailyLog).where(DailyLog.report_id.in_(report_ids)).order_by(DailyLog.log_date))
        )
        flags = list(await db.scalars(select(ReconciliationFlag).where(ReconciliationFlag.report_id.in_(report_ids))))
        assignments = list(
            await db.scalars(
                select(ReportAssignment).where(ReportAssignment.report_id.in_(report_ids)).order_by(ReportAssignment.task_name)
            )
        )
    logs_by: dict = {}
    flags_by: dict = {}
    assignments_by: dict = {}
    for log in logs:
        logs_by.setdefault(log.report_id, []).append(log)
    for flag in flags:
        flags_by.setdefault(flag.report_id, []).append(flag)
    for assignment in assignments:
        assignments_by.setdefault(assignment.report_id, []).append(assignment)

    snapshots: list[MemberSnapshot] = []
    for report, owner in rows:
        own_logs = logs_by.get(report.id, [])
        own_flags = flags_by.get(report.id, [])
        counts, overtime = attendance_totals(own_logs)
        snapshots.append(
            MemberSnapshot(
                report_id=report.id,
                user_id=report.user_id,
                employee_code=owner.employee_code,
                full_name=owner.full_name,
                division=owner.division,
                job_title=owner.job_title,
                status=report.status,
                counts=counts,
                overtime_hours=overtime,
                open_critical=sum(1 for flag in own_flags if flag.severity == FlagSeverity.CRITICAL and not flag.is_resolved),
                open_warning=sum(1 for flag in own_flags if flag.severity == FlagSeverity.WARNING and not flag.is_resolved),
                days=own_logs,
                flags=own_flags,
                assignments=assignments_by.get(report.id, []),
            )
        )
    return period, snapshots
