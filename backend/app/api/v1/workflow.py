"""Approval decisions, audit history, PDF export, and the team workbook."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.enums import FlagSeverity, UserRole
from app.models.report import MonthlyReport
from app.models.user import User
from app.models.workflow import ApprovalLog, AuditTrail, ReconciliationFlag
from app.schemas.report import (
    ApprovalDecision,
    ApprovalEventRead,
    AuditEventRead,
    DecisionResult,
    TeamMemberRead,
    TeamSummaryRead,
)
from app.services.approval import plan_decision
from app.services.audit import add_audit
from app.services.pdf_report import render_pdf, render_report_html
from app.services.report_checks import can_view_report
from app.services.team_summary import load_open_snapshots
from app.services.team_workbook import build_team_workbook

router = APIRouter(prefix="/reports", tags=["workflow"])

_MONTHS = (
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)


def _id_date(value) -> str:
    return f"{value.day} {_MONTHS[value.month - 1]} {value.year}"


def _member_read(member) -> TeamMemberRead:
    return TeamMemberRead(
        report_id=member.report_id,
        employee_code=member.employee_code,
        full_name=member.full_name,
        division=member.division,
        job_title=member.job_title,
        status=member.status,
        wfo=member.counts.get("WFO", 0),
        wfh=member.counts.get("WFH", 0),
        pddn=member.counts.get("PDDN", 0),
        cuti=member.counts.get("CUTI", 0),
        sakit=member.counts.get("SAKIT", 0),
        libur=member.counts.get("LIBUR", 0),
        overtime_hours=member.overtime_hours,
        open_critical=member.open_critical,
        open_warning=member.open_warning,
    )


async def _visible_report(db: AsyncSession, report_id: UUID, user: User) -> MonthlyReport:
    report = await db.get(MonthlyReport, report_id)
    if report is None or not can_view_report(user, report):
        raise HTTPException(status_code=404, detail="Laporan tidak ditemukan")
    return report


async def _approval_events(db: AsyncSession, report_id: UUID) -> list[ApprovalEventRead]:
    rows = (
        await db.execute(
            select(ApprovalLog, User)
            .join(User, ApprovalLog.actor_id == User.id)
            .where(ApprovalLog.report_id == report_id)
            .order_by(ApprovalLog.created_at)
        )
    ).all()
    return [
        ApprovalEventRead(
            id=event.id,
            step_level=event.step_level,
            action=event.action,
            comment=event.comment,
            line_item_ref=event.line_item_ref,
            created_at=event.created_at,
            actor_name=actor.full_name,
            actor_role=actor.role,
        )
        for event, actor in rows
    ]


@router.get("/team-summary", response_model=TeamSummaryRead)
async def team_summary(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TeamSummaryRead:
    try:
        period, members = await load_open_snapshots(db, user)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return TeamSummaryRead(
        period_name=period.name,
        period_start=period.start_date,
        period_end=period.end_date,
        members=[_member_read(member) for member in members],
    )


@router.get("/export/team")
async def export_team(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    if user.role == UserRole.PERSONNEL:
        raise HTTPException(status_code=403, detail="Rekap tim hanya untuk reviewer, project manager, dan admin")
    try:
        period, members = await load_open_snapshots(db, user)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=build_team_workbook(period.name, members),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="rekap-tim.xlsx"'},
    )


@router.get("/{report_id}/approvals", response_model=list[ApprovalEventRead])
async def list_approvals(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ApprovalEventRead]:
    report = await _visible_report(db, report_id, user)
    return await _approval_events(db, report.id)


@router.get("/{report_id}/audit", response_model=list[AuditEventRead])
async def list_audit(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[AuditEventRead]:
    report = await _visible_report(db, report_id, user)
    rows = (
        await db.execute(
            select(AuditTrail, User)
            .outerjoin(User, AuditTrail.changed_by == User.id)
            .where(AuditTrail.entity_id == report.id)
            .order_by(AuditTrail.changed_at.desc())
        )
    ).all()
    return [
        AuditEventRead(
            id=event.id,
            entity_name=event.entity_name,
            changed_at=event.changed_at,
            actor_name=None if actor is None else actor.full_name,
            old_value_json=event.old_value_json,
            new_value_json=event.new_value_json,
        )
        for event, actor in rows
    ]


@router.post("/{report_id}/decision", response_model=DecisionResult)
async def decide_report(
    report_id: UUID,
    payload: ApprovalDecision,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DecisionResult:
    report = await _visible_report(db, report_id, user)
    unresolved = await db.scalar(
        select(func.count())
        .select_from(ReconciliationFlag)
        .where(
            ReconciliationFlag.report_id == report.id,
            ReconciliationFlag.is_resolved.is_(False),
            ReconciliationFlag.severity == FlagSeverity.CRITICAL,
        )
    )
    try:
        planned = plan_decision(report.status, user.role, payload.action, payload.comment or "", int(unresolved or 0))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    previous = report.status.value
    now = datetime.now(timezone.utc)
    report.status = planned.status
    if planned.locks_report:
        report.approved_at = now
        report.locked_at = now
    db.add(
        ApprovalLog(
            report_id=report.id,
            step_level=planned.step_level,
            actor_id=user.id,
            action=payload.action,
            comment=payload.comment or None,
            line_item_ref=payload.line_item_ref,
        )
    )
    add_audit(
        db,
        entity_name="monthly_reports",
        entity_id=report.id,
        changed_by=user.id,
        old={"status": previous},
        new={
            "status": planned.status.value,
            "action": payload.action.value,
            "comment": payload.comment or None,
            "line_item_ref": payload.line_item_ref,
        },
    )
    await db.commit()
    await db.refresh(report)
    return DecisionResult(
        report_id=report.id,
        status=report.status,
        approved_at=report.approved_at,
        locked_at=report.locked_at,
    )


@router.get("/{report_id}/pdf")
async def export_pdf(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    await _visible_report(db, report_id, user)
    try:
        period, members = await load_open_snapshots(db, user)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    member = next((item for item in members if item.report_id == report_id), None)
    if member is None:
        raise HTTPException(status_code=404, detail="Laporan tidak ditemukan pada periode terbuka")
    approvals = await _approval_events(db, report_id)
    reviewer = await db.scalar(
        select(User.full_name).where(User.role == UserRole.REVIEWER_L1, User.is_active.is_(True)).order_by(User.full_name)
    )
    manager = await db.scalar(
        select(User.full_name).where(User.role == UserRole.PROJECT_MANAGER, User.is_active.is_(True)).order_by(User.full_name)
    )
    html = render_report_html(
        member,
        period.name,
        f"{_id_date(period.start_date)} – {_id_date(period.end_date)}",
        [
            {"action": item.action.value, "actor_name": item.actor_name, "comment": item.comment}
            for item in approvals
        ],
        reviewer or "Reviewer level 1",
        manager or "Project manager",
    )
    try:
        content = render_pdf(html)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    filename = f"{member.employee_code}-laporan.pdf"
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
