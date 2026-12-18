"""Validate and apply personnel edits to assignments and daily logs."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.report import DailyLog, MonthlyReport, ReportAssignment

MONTH_OFFSETS = ("-1", "0", "1")
WEEKS = ("M1", "M2", "M3", "M4")
PHASES = {"empty", "plan", "progress", "done", "issue"}


def parse_schedule(value: dict) -> dict:
    if not isinstance(value, dict):
        raise ValueError("Matriks jadwal harus berisi bulan -1, berjalan, dan +1")
    parsed: dict[str, dict[str, str]] = {}
    for offset in MONTH_OFFSETS:
        weeks = value.get(offset)
        if not isinstance(weeks, dict):
            raise ValueError("Setiap bulan jadwal harus berisi M1 sampai M4")
        parsed[offset] = {}
        for week in WEEKS:
            phase = weeks.get(week, "empty")
            if phase not in PHASES:
                raise ValueError("Fase jadwal hanya boleh kosong, rencana, berjalan, selesai, atau isu")
            parsed[offset][week] = phase
    return parsed


def parse_team(value: dict) -> dict:
    if not isinstance(value, dict):
        raise ValueError("Tim penugasan tidak lengkap")
    members = value.get("M") or []
    if isinstance(members, str):
        members = [part.strip() for part in members.split(",") if part.strip()]
    if not isinstance(members, list):
        raise ValueError("Anggota tim harus berupa daftar nama")
    return {
        "DD": str(value.get("DD") or "")[:120],
        "AD": str(value.get("AD") or "")[:120],
        "M": [str(name).strip()[:120] for name in members if str(name).strip()],
    }


def _apply_assignment(row: ReportAssignment, item) -> None:
    row.task_name = item.task_name.strip()
    row.task_type = item.task_type
    row.status_code = item.status_code
    row.team_members_json = parse_team(item.team_members_json)
    row.schedule_matrix_json = parse_schedule(item.schedule_matrix_json)
    row.weight_pct = Decimal(item.weight_pct).quantize(Decimal("0.01"))
    row.activity_log = item.activity_log.strip()
    row.issue_resolution = item.issue_resolution.strip()
    row.pending_issue_plan = item.pending_issue_plan.strip()


async def replace_assignments(db: AsyncSession, report: MonthlyReport, items: list) -> None:
    ids = [item.id for item in items if item.id is not None]
    if len(ids) != len(set(ids)):
        raise ValueError("Satu penugasan tidak boleh dikirim dua kali")
    existing = {
        row.id: row
        for row in await db.scalars(select(ReportAssignment).where(ReportAssignment.report_id == report.id))
    }
    kept: set[UUID] = set()
    for item in items:
        if item.id is None:
            row = ReportAssignment(report_id=report.id, task_name=item.task_name, task_type=item.task_type, status_code=item.status_code, team_members_json={}, schedule_matrix_json={}, weight_pct=item.weight_pct)
            _apply_assignment(row, item)
            db.add(row)
            continue
        row = existing.get(item.id)
        if row is None:
            raise ValueError("Penugasan tidak ditemukan pada laporan ini")
        _apply_assignment(row, item)
        kept.add(item.id)
    stale = [row_id for row_id in existing if row_id not in kept]
    if stale:
        await db.execute(delete(ReportAssignment).where(ReportAssignment.id.in_(stale)))
    await db.flush()


async def update_daily_log(db: AsyncSession, report: MonthlyReport, log_id: UUID, item) -> None:
    row = await db.get(DailyLog, log_id)
    if row is None or row.report_id != report.id:
        raise ValueError("Log harian tidak ditemukan pada laporan ini")
    row.day_status = item.day_status
    row.clock_in = item.clock_in
    row.clock_out = item.clock_out
    row.overtime_start = item.overtime_start
    row.overtime_hours = Decimal(item.overtime_hours).quantize(Decimal("0.01"))
    row.daily_activity_notes = item.daily_activity_notes.strip()
    await db.flush()
