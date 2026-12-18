from datetime import date, time
from decimal import Decimal
from types import SimpleNamespace

import pytest
from openpyxl import load_workbook

from app.models.enums import ApprovalAction, DayStatus, ReportStatus, UserRole
from app.services.approval import plan_decision
from app.services.pdf_report import render_report_html
from app.services.team_summary import MemberSnapshot, attendance_totals
from app.services.team_workbook import build_team_workbook


def test_reviewer_approves_submitted_report():
    planned = plan_decision(ReportStatus.SUBMITTED, UserRole.REVIEWER_L1, ApprovalAction.APPROVE_L1, "", 0)
    assert planned.status == ReportStatus.REVIEWED_L1
    assert planned.step_level == 1
    assert planned.locks_report is False


def test_manager_gives_final_approval():
    planned = plan_decision(ReportStatus.REVIEWED_L1, UserRole.PROJECT_MANAGER, ApprovalAction.APPROVE_FINAL, "Sesuai", 0)
    assert planned.status == ReportStatus.APPROVED
    assert planned.locks_report is True


def test_manager_cannot_skip_level_one():
    with pytest.raises(ValueError):
        plan_decision(ReportStatus.SUBMITTED, UserRole.PROJECT_MANAGER, ApprovalAction.APPROVE_FINAL, "", 0)


def test_revision_requires_a_comment_and_critical_flags_block_approval():
    with pytest.raises(ValueError, match="Komentar"):
        plan_decision(ReportStatus.SUBMITTED, UserRole.REVIEWER_L1, ApprovalAction.REQUEST_REVISION, "  ", 0)
    with pytest.raises(ValueError, match="kritis"):
        plan_decision(ReportStatus.SUBMITTED, UserRole.ADMIN, ApprovalAction.APPROVE_L1, "", 2)


def test_attendance_totals_count_each_status():
    logs = [
        SimpleNamespace(day_status=DayStatus.WFO, overtime_hours=Decimal("1.50")),
        SimpleNamespace(day_status=DayStatus.WFH, overtime_hours=0),
        SimpleNamespace(day_status=DayStatus.LIBUR, overtime_hours=0),
    ]
    counts, overtime = attendance_totals(logs)
    assert counts["WFO"] == 1
    assert counts["WFH"] == 1
    assert counts["LIBUR"] == 1
    assert overtime == Decimal("1.50")


def _member() -> MemberSnapshot:
    day = SimpleNamespace(
        log_date=date(2026, 9, 10),
        day_status=DayStatus.WFH,
        clock_in=time(8, 0),
        clock_out=time(17, 0),
        overtime_hours=Decimal("0"),
        daily_activity_notes="Menyusun rekap.",
    )
    assignment = SimpleNamespace(task_name="Rekap absensi", task_type="P", status_code="DONE", weight_pct=Decimal("100"))
    return MemberSnapshot(
        report_id=None,
        user_id=None,
        employee_code="EMP001",
        full_name="Andi Pratama",
        division="Operasi",
        job_title="Analis Personel",
        status=ReportStatus.DRAFT,
        counts={"WFO": 0, "WFH": 1, "PDDN": 0, "CUTI": 0, "SAKIT": 0, "LIBUR": 0},
        overtime_hours=Decimal("0"),
        open_critical=0,
        open_warning=0,
        days=[day],
        assignments=[assignment],
    )


def test_pdf_html_includes_signature_blocks():
    html = render_report_html(
        _member(),
        "10 September - 9 Oktober 2026",
        "10 September 2026 – 9 Oktober 2026",
        [],
        "Dewi Lestari",
        "Budi Santoso",
    )
    assert "Tanda tangan" in html
    assert "Reviewer level 1" in html
    assert "Project manager" in html
    assert "Andi Pratama" in html


def test_team_workbook_has_three_sheets():
    book = load_workbook(filename=__import__("io").BytesIO(build_team_workbook("Periode uji", [_member()])))
    assert book.sheetnames == ["Ringkasan", "Absensi", "Temuan"]
    assert book["Ringkasan"]["B2"].value == "Andi Pratama"
    assert book["Absensi"]["D2"].value == "WFH"
