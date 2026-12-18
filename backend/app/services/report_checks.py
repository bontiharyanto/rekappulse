"""Load a monthly report, evaluate rules, and replace open system flags."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import ApprovalAction, BatchStatus, FlagSeverity, ReportStatus, UserRole
from app.models.period import ReportingPeriod
from app.models.report import DailyLog, MonthlyReport, ReportAssignment
from app.models.user import User
from app.models.workflow import ApprovalLog, ReconciliationFlag
from app.models.excel import ExternalExcelRecord, UploadedExcelBatch
from app.services.audit import add_audit
from app.services.reconciliation import (
    WEIGHT_SUM_INVALID,
    DailyFact,
    ExternalFact,
    FlagDraft,
    evaluate_report,
    flags_to_insert,
)


async def evaluate_stored_report(db: AsyncSession, report: MonthlyReport) -> list[FlagDraft]:
    period = await db.get(ReportingPeriod, report.period_id)
    holidays = [date.fromisoformat(value) for value in (period.holidays_json if period else [])]
    weights = list(
        await db.scalars(select(ReportAssignment.weight_pct).where(ReportAssignment.report_id == report.id))
    )
    logs = list(await db.scalars(select(DailyLog).where(DailyLog.report_id == report.id).order_by(DailyLog.log_date)))
    external_rows = (
        await db.execute(
            select(ExternalExcelRecord, UploadedExcelBatch.created_at)
            .join(UploadedExcelBatch, ExternalExcelRecord.batch_id == UploadedExcelBatch.id)
            .where(
                UploadedExcelBatch.period_id == report.period_id,
                UploadedExcelBatch.status == BatchStatus.COMMITTED,
                ExternalExcelRecord.user_id == report.user_id,
                ExternalExcelRecord.is_valid.is_(True),
                ExternalExcelRecord.record_date.is_not(None),
            )
            .order_by(UploadedExcelBatch.created_at.asc())
        )
    ).all()

    daily = [
        DailyFact(
            id=log.id,
            log_date=log.log_date,
            day_status=log.day_status.value if hasattr(log.day_status, "value") else str(log.day_status),
            clock_in=log.clock_in,
            clock_out=log.clock_out,
            overtime_hours=Decimal(log.overtime_hours),
            daily_activity_notes=log.daily_activity_notes,
        )
        for log in logs
    ]
    external = [
        ExternalFact(
            source_category=record.source_category.value if hasattr(record.source_category, "value") else str(record.source_category),
            record_date=record.record_date,
            raw_status=record.raw_status,
            clock_in=record.clock_in,
            clock_out=record.clock_out,
            overtime_hours=None if record.overtime_hours is None else Decimal(record.overtime_hours),
            reference_no=record.reference_no,
            notes=record.notes,
        )
        for record, _created_at in external_rows
        if record.record_date is not None
    ]
    return evaluate_report(
        daily_logs=daily,
        external_records=external,
        assignment_weights=[Decimal(weight) for weight in weights],
        holidays=holidays,
    )


async def refresh_flags(db: AsyncSession, report: MonthlyReport) -> list[ReconciliationFlag]:
    drafts = await evaluate_stored_report(db, report)
    existing = list(
        await db.scalars(select(ReconciliationFlag).where(ReconciliationFlag.report_id == report.id))
    )
    kept = {
        (flag.rule_code, flag.daily_log_id)
        for flag in existing
        if flag.is_resolved or (flag.personnel_clarification or "").strip()
    }
    await db.execute(
        delete(ReconciliationFlag).where(
            ReconciliationFlag.report_id == report.id,
            ReconciliationFlag.is_resolved.is_(False),
            ReconciliationFlag.personnel_clarification.is_(None),
        )
    )
    created: list[ReconciliationFlag] = []
    for draft in flags_to_insert(drafts, kept):
        flag = ReconciliationFlag(
            report_id=report.id,
            daily_log_id=draft.daily_log_id,
            rule_code=draft.rule_code,
            severity=FlagSeverity(draft.severity),
            message=draft.message,
            is_resolved=False,
        )
        db.add(flag)
        created.append(flag)
    await db.flush()
    return list(await db.scalars(select(ReconciliationFlag).where(ReconciliationFlag.report_id == report.id)))


def can_view_report(user: User, report: MonthlyReport) -> bool:
    return user.role != UserRole.PERSONNEL or report.user_id == user.id


def can_submit_report(user: User, report: MonthlyReport) -> bool:
    return user.role == UserRole.ADMIN or report.user_id == user.id


def can_edit_report(user: User, report: MonthlyReport) -> bool:
    editable = report.status in {ReportStatus.DRAFT, ReportStatus.NEED_REVISION}
    return editable and (user.role == UserRole.ADMIN or report.user_id == user.id)


def can_clarify_report(user: User, report: MonthlyReport) -> bool:
    if report.status == ReportStatus.APPROVED:
        return False
    return user.role == UserRole.ADMIN or report.user_id == user.id


def can_resolve_flag(user: User) -> bool:
    return user.role in {UserRole.ADMIN, UserRole.REVIEWER_L1, UserRole.PROJECT_MANAGER}


async def submit_report(db: AsyncSession, report: MonthlyReport, actor: User) -> Optional[str]:
    """Move a draft forward when weights sum to 100. Returns a blocking message otherwise."""

    if report.status not in {ReportStatus.DRAFT, ReportStatus.NEED_REVISION}:
        return "Laporan ini tidak dapat diajukan pada status saat ini"
    flags = await refresh_flags(db, report)
    blocking = next(
        (flag.message for flag in flags if flag.rule_code == WEIGHT_SUM_INVALID and not flag.is_resolved),
        None,
    )
    if blocking:
        return blocking
    previous = report.status.value
    report.status = ReportStatus.SUBMITTED
    report.submitted_at = datetime.now(timezone.utc)
    db.add(
        ApprovalLog(
            report_id=report.id,
            step_level=1,
            actor_id=actor.id,
            action=ApprovalAction.SUBMIT,
            comment=None,
            line_item_ref=None,
        )
    )
    add_audit(
        db,
        entity_name="monthly_reports",
        entity_id=report.id,
        changed_by=actor.id,
        old={"status": previous},
        new={"status": ReportStatus.SUBMITTED.value, "action": ApprovalAction.SUBMIT.value},
    )
    return None
