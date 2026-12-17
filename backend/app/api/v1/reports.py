from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.enums import UserRole
from app.models.period import ReportingPeriod
from app.models.report import MonthlyReport
from app.models.user import User
from app.models.workflow import ReconciliationFlag
from app.schemas.excel import FlagRead
from app.schemas.report import ReportSummary
from app.services.report_checks import can_submit_report, can_view_report, refresh_flags, submit_report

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
