"""Consolidated team workbook for the open reporting period."""

from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.services.team_summary import MemberSnapshot

HEADER_FILL = PatternFill("solid", fgColor="1A2421")
HEADER_FONT = Font(color="F6F1EA", bold=True, name="Calibri")


def _header(sheet, titles: list[str]) -> None:
    for index, title in enumerate(titles, start=1):
        cell = sheet.cell(1, index, title)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(vertical="center")
        sheet.column_dimensions[get_column_letter(index)].width = max(14, len(title) + 2)
    sheet.freeze_panes = "A2"
    sheet.row_dimensions[1].height = 22


def build_team_workbook(period_name: str, members: list[MemberSnapshot]) -> bytes:
    book = Workbook()
    summary = book.active
    summary.title = "Ringkasan"
    _header(
        summary,
        ["Kode", "Nama", "Divisi", "Status", "WFO", "WFH", "PDDN", "Cuti", "Sakit", "Libur", "Lembur", "Kritis", "Peringatan"],
    )
    for row_index, member in enumerate(members, start=2):
        status = member.status.value if hasattr(member.status, "value") else str(member.status)
        values = [
            member.employee_code,
            member.full_name,
            member.division,
            status,
            member.counts.get("WFO", 0),
            member.counts.get("WFH", 0),
            member.counts.get("PDDN", 0),
            member.counts.get("CUTI", 0),
            member.counts.get("SAKIT", 0),
            member.counts.get("LIBUR", 0),
            float(member.overtime_hours),
            member.open_critical,
            member.open_warning,
        ]
        for column, value in enumerate(values, start=1):
            summary.cell(row_index, column, value)
    summary.cell(len(members) + 3, 1, f"Periode {period_name}")
    summary.auto_filter.ref = f"A1:M{max(len(members) + 1, 1)}"

    daily = book.create_sheet("Absensi")
    _header(daily, ["Kode", "Nama", "Tanggal", "Status", "Masuk", "Pulang", "Lembur", "Catatan"])
    cursor = 2
    for member in members:
        for log in member.days:
            status = log.day_status.value if hasattr(log.day_status, "value") else str(log.day_status)
            values = [
                member.employee_code,
                member.full_name,
                log.log_date.isoformat(),
                status,
                "" if log.clock_in is None else log.clock_in.strftime("%H:%M"),
                "" if log.clock_out is None else log.clock_out.strftime("%H:%M"),
                float(log.overtime_hours),
                log.daily_activity_notes,
            ]
            for column, value in enumerate(values, start=1):
                daily.cell(cursor, column, value)
            cursor += 1

    flags = book.create_sheet("Temuan")
    _header(flags, ["Kode", "Nama", "Aturan", "Tingkat", "Pesan", "Selesai", "Klarifikasi"])
    cursor = 2
    for member in members:
        for flag in member.flags:
            severity = flag.severity.value if hasattr(flag.severity, "value") else str(flag.severity)
            values = [
                member.employee_code,
                member.full_name,
                flag.rule_code,
                severity,
                flag.message,
                "Ya" if flag.is_resolved else "Tidak",
                flag.personnel_clarification or "",
            ]
            for column, value in enumerate(values, start=1):
                flags.cell(cursor, column, value)
            cursor += 1

    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()
