from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.enums import FlagSeverity, PeriodStatus, ReportStatus, UserRole
from app.models.period import ReportingPeriod
from app.models.report import DailyLog, MonthlyReport, ReportAssignment
from app.models.user import User
from app.models.workflow import ReconciliationFlag
from app.schemas.excel import FlagRead
from app.schemas.report import (
    AssignmentReplace,
    ClarificationWrite,
    DailyLogUpdate,
    DashboardFlag,
    DashboardOverview,
    DashboardReportCard,
    ReportDetail,
    ReportSummary,
    ResolveFlagWrite,
)
from app.services.report_checks import (
    can_clarify_report,
    can_edit_report,
    can_resolve_flag,
    can_submit_report,
    can_view_report,
    refresh_flags,
    submit_report,
)
from app.services.audit import add_audit
from app.services.report_editor import replace_assignments, update_daily_log

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("", response_model=list[ReportSummary])
async def list_reports(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ReportSummary]:
    stmt = (
        select(MonthlyReport, User.full_name, ReportingPeriod.name)
        .join(User, MonthlyReport.user_id == User.id)
        .join(ReportingPeriod, MonthlyReport.period_id == ReportingPeriod.id)
        .order_by(MonthlyReport.created_at.desc())
    )
    if user.role == UserRole.PERSONNEL:
        stmt = stmt.where(MonthlyReport.user_id == user.id)

    rows = (await db.execute(stmt)).all()
    return [
        ReportSummary(
            id=report.id,
            user_id=report.user_id,
            period_id=report.period_id,
            owner_name=owner_name,
            period_name=period_name,
            status=report.status,
            submitted_at=report.submitted_at,
            approved_at=report.approved_at,
            locked_at=report.locked_at,
        )
        for report, owner_name, period_name in rows
    ]


@router.get("/overview", response_model=DashboardOverview)
async def report_overview(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DashboardOverview:
    period = await db.scalar(
        select(ReportingPeriod)
        .where(ReportingPeriod.status == PeriodStatus.OPEN)
        .order_by(ReportingPeriod.start_date.desc())
    )
    stmt = (
        select(MonthlyReport, User, ReportingPeriod.name)
        .join(User, MonthlyReport.user_id == User.id)
        .join(ReportingPeriod, MonthlyReport.period_id == ReportingPeriod.id)
        .order_by(User.full_name)
    )
    if period is not None:
        stmt = stmt.where(MonthlyReport.period_id == period.id)
    if user.role == UserRole.PERSONNEL:
        stmt = stmt.where(MonthlyReport.user_id == user.id)
    rows = (await db.execute(stmt)).all()
    report_ids = [report.id for report, _owner, _period_name in rows]
    flags = []
    if report_ids:
        flags = list(
            await db.scalars(
                select(ReconciliationFlag).where(
                    ReconciliationFlag.report_id.in_(report_ids),
                    ReconciliationFlag.is_resolved.is_(False),
                )
            )
        )
    grouped: dict = {}
    for flag in flags:
        grouped.setdefault(flag.report_id, []).append(flag)

    cards: list[DashboardReportCard] = []
    for report, owner, period_name in rows:
        own_flags = grouped.get(report.id, [])
        cards.append(
            DashboardReportCard(
                id=report.id,
                user_id=report.user_id,
                owner_name=owner.full_name,
                employee_code=owner.employee_code,
                division=owner.division,
                period_name=period_name,
                status=report.status,
                critical_count=sum(1 for flag in own_flags if flag.severity == FlagSeverity.CRITICAL),
                warning_count=sum(1 for flag in own_flags if flag.severity == FlagSeverity.WARNING),
                flags=[
                    DashboardFlag(id=flag.id, rule_code=flag.rule_code, severity=flag.severity, message=flag.message)
                    for flag in own_flags
                ],
            )
        )

    unfinished = {ReportStatus.DRAFT, ReportStatus.NEED_REVISION}
    waiting = {ReportStatus.SUBMITTED, ReportStatus.REVIEWED_L1}
    return DashboardOverview(
        period_name=None if period is None else period.name,
        period_start=None if period is None else period.start_date,
        period_end=None if period is None else period.end_date,
        holidays=[] if period is None else list(period.holidays_json),
        draft_count=sum(1 for card in cards if card.status in unfinished),
        waiting_count=sum(1 for card in cards if card.status in waiting),
        critical_count=sum(card.critical_count for card in cards),
        warning_count=sum(card.warning_count for card in cards),
        reports=cards,
    )


async def _report_detail(db: AsyncSession, report: MonthlyReport, user: User) -> ReportDetail:
    owner = await db.get(User, report.user_id)
    period = await db.get(ReportingPeriod, report.period_id)
    if owner is None or period is None:
        raise HTTPException(status_code=404, detail="Laporan tidak ditemukan")
    assignments = list(
        await db.scalars(
            select(ReportAssignment).where(ReportAssignment.report_id == report.id).order_by(ReportAssignment.task_name)
        )
    )
    logs = list(
        await db.scalars(select(DailyLog).where(DailyLog.report_id == report.id).order_by(DailyLog.log_date))
    )
    flags = list(
        await db.scalars(
            select(ReconciliationFlag)
            .where(ReconciliationFlag.report_id == report.id)
            .order_by(ReconciliationFlag.severity.desc(), ReconciliationFlag.rule_code)
        )
    )
    return ReportDetail(
        id=report.id,
        user_id=report.user_id,
        period_id=report.period_id,
        owner_name=owner.full_name,
        employee_code=owner.employee_code,
        division=owner.division,
        job_title=owner.job_title,
        period_name=period.name,
        period_start=period.start_date,
        period_end=period.end_date,
        holidays=list(period.holidays_json),
        status=report.status,
        editable=can_edit_report(user, report),
        can_clarify=can_clarify_report(user, report),
        can_resolve=can_resolve_flag(user),
        weight_total=sum((row.weight_pct for row in assignments), Decimal("0")),
        assignments=assignments,
        daily_logs=logs,
        flags=flags,
    )


def _require_edit(user: User, report: MonthlyReport) -> None:
    if not can_edit_report(user, report):
        raise HTTPException(status_code=409, detail="Laporan hanya dapat diubah saat status draf atau perlu revisi")


@router.get("/{report_id}", response_model=ReportDetail)
async def get_report(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReportDetail:
    report = await _visible_report(db, report_id, user)
    return await _report_detail(db, report, user)


@router.put("/{report_id}/assignments", response_model=ReportDetail)
async def save_assignments(
    report_id: UUID,
    payload: AssignmentReplace,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReportDetail:
    report = await _visible_report(db, report_id, user)
    _require_edit(user, report)
    try:
        await replace_assignments(db, report, payload.assignments)
        await refresh_flags(db, report)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    add_audit(
        db,
        entity_name="report_assignments",
        entity_id=report.id,
        changed_by=user.id,
        old=None,
        new={"assignment_count": len(payload.assignments)},
    )
    await db.commit()
    await db.refresh(report)
    return await _report_detail(db, report, user)


@router.patch("/{report_id}/daily-logs/{log_id}", response_model=ReportDetail)
async def save_daily_log(
    report_id: UUID,
    log_id: UUID,
    payload: DailyLogUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReportDetail:
    report = await _visible_report(db, report_id, user)
    _require_edit(user, report)
    try:
        await update_daily_log(db, report, log_id, payload)
        await refresh_flags(db, report)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    add_audit(
        db,
        entity_name="daily_logs",
        entity_id=report.id,
        changed_by=user.id,
        old=None,
        new={"log_id": str(log_id), "day_status": payload.day_status.value},
    )
    await db.commit()
    await db.refresh(report)
    return await _report_detail(db, report, user)


@router.post("/{report_id}/flags/{flag_id}/clarification", response_model=ReportDetail)
async def clarify_flag(
    report_id: UUID,
    flag_id: UUID,
    payload: ClarificationWrite,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReportDetail:
    report = await _visible_report(db, report_id, user)
    if not can_clarify_report(user, report):
        detail = (
            "Klarifikasi tidak dapat diubah pada laporan yang sudah disetujui"
            if report.user_id == user.id or user.role == UserRole.ADMIN
            else "Hanya pemilik laporan yang dapat menulis klarifikasi"
        )
        status = 409 if report.user_id == user.id or user.role == UserRole.ADMIN else 403
        raise HTTPException(status_code=status, detail=detail)
    flag = await db.get(ReconciliationFlag, flag_id)
    if flag is None or flag.report_id != report.id:
        raise HTTPException(status_code=404, detail="Temuan tidak ditemukan")
    flag.personnel_clarification = payload.personnel_clarification
    flag.is_resolved = False
    flag.resolved_by = None
    add_audit(
        db,
        entity_name="reconciliation_flags",
        entity_id=report.id,
        changed_by=user.id,
        old=None,
        new={"flag_id": str(flag_id), "clarification": payload.personnel_clarification},
    )
    await db.commit()
    await db.refresh(report)
    return await _report_detail(db, report, user)


@router.post("/{report_id}/flags/{flag_id}/resolve", response_model=ReportDetail)
async def resolve_flag(
    report_id: UUID,
    flag_id: UUID,
    payload: ResolveFlagWrite,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReportDetail:
    report = await _visible_report(db, report_id, user)
    if not can_resolve_flag(user):
        raise HTTPException(status_code=403, detail="Anda tidak memiliki akses untuk menutup temuan")
    flag = await db.get(ReconciliationFlag, flag_id)
    if flag is None or flag.report_id != report.id:
        raise HTTPException(status_code=404, detail="Temuan tidak ditemukan")
    if payload.is_resolved and not (flag.personnel_clarification or "").strip():
        raise HTTPException(status_code=422, detail="Tandai selesai setelah personel menulis klarifikasi")
    flag.is_resolved = payload.is_resolved
    flag.resolved_by = user.id if payload.is_resolved else None
    await db.commit()
    await db.refresh(report)
    return await _report_detail(db, report, user)


async def _visible_report(db: AsyncSession, report_id: UUID, user: User) -> MonthlyReport:
    report = await db.get(MonthlyReport, report_id)
    if report is None or not can_view_report(user, report):
        raise HTTPException(status_code=404, detail="Laporan tidak ditemukan")
    return report


@router.get("/{report_id}/flags", response_model=list[FlagRead])
async def list_flags(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ReconciliationFlag]:
    report = await _visible_report(db, report_id, user)
    rows = await db.scalars(select(ReconciliationFlag).where(ReconciliationFlag.report_id == report.id))
    return list(rows)


@router.post("/{report_id}/reconcile", response_model=list[FlagRead])
async def reconcile_report(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ReconciliationFlag]:
    report = await _visible_report(db, report_id, user)
    flags = await refresh_flags(db, report)
    await db.commit()
    return flags


@router.post("/{report_id}/submit", response_model=ReportSummary)
async def submit_monthly_report(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReportSummary:
    report = await _visible_report(db, report_id, user)
    if not can_submit_report(user, report):
        raise HTTPException(status_code=403, detail="Anda tidak memiliki akses untuk tindakan ini")
    blocking = await submit_report(db, report, user)
    if blocking:
        await db.commit()
        raise HTTPException(status_code=422, detail=blocking)
    await db.commit()
    await db.refresh(report)
    owner = await db.get(User, report.user_id)
    period = await db.get(ReportingPeriod, report.period_id)
    return ReportSummary(
        id=report.id,
        user_id=report.user_id,
        period_id=report.period_id,
        owner_name="" if owner is None else owner.full_name,
        period_name="" if period is None else period.name,
        status=report.status,
        submitted_at=report.submitted_at,
        approved_at=report.approved_at,
        locked_at=report.locked_at,
    )
