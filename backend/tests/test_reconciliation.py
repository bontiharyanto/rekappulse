from __future__ import annotations

from datetime import date, time
from decimal import Decimal
from uuid import uuid4

from openpyxl import Workbook

from app.models.enums import DayStatus, SourceCategory
from app.services.excel_ingest import load_table, parse_mapped_rows
from app.services.reconciliation import (
    DailyFact,
    ExternalFact,
    FlagDraft,
    WEIGHT_SUM_INVALID,
    clocks_differ,
    evaluate_report,
    flags_to_insert,
    weight_is_valid,
)


def log(
    day: date,
    status: str = DayStatus.WFO.value,
    clock_in: time | None = time(8, 0),
    clock_out: time | None = time(17, 0),
    overtime: str = "0",
    notes: str = "",
) -> DailyFact:
    return DailyFact(
        id=uuid4(),
        log_date=day,
        day_status=status,
        clock_in=clock_in,
        clock_out=clock_out,
        overtime_hours=Decimal(overtime),
        daily_activity_notes=notes,
    )


def external(
    category: str,
    day: date,
    status: str | None = None,
    clock_in: time | None = None,
    clock_out: time | None = None,
    overtime: str | None = None,
) -> ExternalFact:
    return ExternalFact(
        source_category=category,
        record_date=day,
        raw_status=status,
        clock_in=clock_in,
        clock_out=clock_out,
        overtime_hours=None if overtime is None else Decimal(overtime),
    )


def codes(flags: list[FlagDraft]) -> list[str]:
    return [flag.rule_code for flag in flags]


def test_clocks_within_fifteen_minutes_match():
    assert not clocks_differ(time(8, 0), time(8, 15))
    assert clocks_differ(time(8, 0), time(8, 16))


def test_attendance_mismatch_on_status_and_late_clock():
    day = date(2026, 9, 10)
    entry = log(day, DayStatus.WFH.value, time(8, 0), time(17, 0))
    flags = evaluate_report(
        [entry],
        [external(SourceCategory.ABSENSI.value, day, "WFO", time(8, 20), time(17, 0))],
        [Decimal("100")],
        [],
    )
    assert codes(flags) == ["ATTENDANCE_MISMATCH"]
    assert "status" in flags[0].message
    assert "jam masuk" in flags[0].message


def test_attendance_alias_and_exact_tolerance_pass():
    day = date(2026, 9, 11)
    entry = log(day, DayStatus.WFO.value, time(8, 0), time(17, 0))
    flags = evaluate_report(
        [entry],
        [external(SourceCategory.ABSENSI.value, day, "Hadir", time(8, 15), time(16, 50))],
        [Decimal("40"), Decimal("60")],
        [],
    )
    assert flags == []


def test_leave_conflict_is_critical_for_work_or_overtime():
    day = date(2026, 9, 14)
    working = log(day, DayStatus.WFO.value, overtime="1")
    resting = log(date(2026, 9, 15), DayStatus.CUTI.value, clock_in=None, clock_out=None)
    flags = evaluate_report(
        [working, resting],
        [
            external(SourceCategory.CUTI_SAKIT.value, working.log_date, "SAKIT"),
            external(SourceCategory.CUTI_SAKIT.value, resting.log_date, "CUTI"),
        ],
        [Decimal("100")],
        [],
    )
    assert codes(flags) == ["LEAVE_CONFLICT", "OVERTIME_UNVERIFIED"]
    assert flags[0].severity == "CRITICAL"
    assert flags[0].daily_log_id == working.id


def test_overtime_requires_notes_and_matching_form():
    day = date(2026, 9, 16)
    entry = log(day, overtime="2", notes="Tutup buku")
    missing = evaluate_report([entry], [], [Decimal("100")], [])
    assert codes(missing) == ["OVERTIME_UNVERIFIED"]

    matched = evaluate_report(
        [entry],
        [external(SourceCategory.FORM_LEMBUR.value, day, overtime="2")],
        [Decimal("100")],
        [],
    )
    assert matched == []

    hours_differ = evaluate_report(
        [entry],
        [external(SourceCategory.FORM_LEMBUR.value, day, overtime="3")],
        [Decimal("100")],
        [],
    )
    assert "jam lembur" in hours_differ[0].message


def test_weekend_and_holiday_work_need_proof_but_plain_libur_does_not():
    saturday = date(2026, 9, 12)
    holiday = date(2026, 9, 28)
    sunday_off = date(2026, 9, 13)
    worked = log(saturday, DayStatus.WFH.value, notes="")
    on_holiday = log(holiday, DayStatus.WFO.value, notes="Piket", overtime="0")
    off = log(sunday_off, DayStatus.LIBUR.value, clock_in=None, clock_out=None)
    flags = evaluate_report(
        [worked, on_holiday, off],
        [external(SourceCategory.FORM_LEMBUR.value, holiday, overtime="0")],
        [Decimal("100")],
        [holiday],
    )
    assert [flag.daily_log_id for flag in flags] == [worked.id]
    assert flags[0].rule_code == "OVERTIME_UNVERIFIED"


def test_pddn_mismatch_with_and_without_daily_log():
    covered = date(2026, 9, 17)
    missing = date(2026, 9, 18)
    entry = log(covered, DayStatus.WFO.value)
    flags = evaluate_report(
        [entry],
        [
            external(SourceCategory.FORM_PDDN.value, covered),
            external(SourceCategory.FORM_PDDN.value, missing),
        ],
        [Decimal("100")],
        [],
    )
    assert codes(flags) == ["PDDN_MISMATCH", "PDDN_MISMATCH"]
    assert flags[0].daily_log_id == entry.id
    assert flags[1].daily_log_id is None

    aligned = evaluate_report(
        [log(covered, DayStatus.PDDN.value)],
        [external(SourceCategory.FORM_PDDN.value, covered)],
        [Decimal("100")],
        [],
    )
    assert aligned == []


def test_weight_sum_blocks_when_not_exactly_100():
    assert weight_is_valid([Decimal("33.34"), Decimal("33.33"), Decimal("33.33")])
    assert not weight_is_valid([Decimal("60"), Decimal("30")])
    flags = evaluate_report([], [], [Decimal("60"), Decimal("30")], [])
    assert codes(flags) == [WEIGHT_SUM_INVALID]
    assert flags[0].severity == "CRITICAL"
    assert "90.00" in flags[0].message


def test_existing_clarified_flag_is_not_duplicated():
    draft = FlagDraft("PDDN_MISMATCH", "WARNING", "selisih", uuid4())
    assert flags_to_insert([draft], {(draft.rule_code, draft.daily_log_id)}) == []
    assert flags_to_insert([draft], set()) == [draft]


def test_csv_and_xlsx_mapping_marks_unknown_employee(tmp_path):
    csv_text = "Kode,Tanggal,Status,Masuk,Pulang\nEMP001,2026-09-10,WFH,08:00,17:00\nZZZ,10/09/2026,WFO,08:00,17:00\n"
    rows = load_table(csv_text.encode(), "absensi.csv")
    users = {"EMP001": uuid4()}
    parsed = parse_mapped_rows(
        rows,
        0,
        {
            "employee_code": "Kode",
            "record_date": "Tanggal",
            "raw_status": "Status",
            "clock_in": "Masuk",
            "clock_out": "Pulang",
        },
        SourceCategory.ABSENSI.value,
        users,
    )
    assert parsed[0].is_valid
    assert parsed[0].record_date == date(2026, 9, 10)
    assert parsed[0].clock_in == time(8, 0)
    assert parsed[0].raw_status == "WFH"
    assert not parsed[1].is_valid
    assert "ZZZ" in (parsed[1].parse_error or "")

    book = Workbook()
    sheet = book.active
    sheet.append(["NIP", "Tgl", "Jam"])
    sheet.append(["EMP002", datetime_cell(), 2])
    path = tmp_path / "lembur.xlsx"
    book.save(path)
    xlsx_rows = load_table(path.read_bytes(), path.name)
    lembur = parse_mapped_rows(
        xlsx_rows,
        0,
        {"employee_code": "NIP", "record_date": "Tgl", "overtime_hours": "Jam"},
        SourceCategory.FORM_LEMBUR.value,
        {"EMP002": uuid4()},
    )
    assert lembur[0].is_valid
    assert lembur[0].overtime_hours == Decimal("2.00")


def datetime_cell():
    from datetime import datetime

    return datetime(2026, 9, 18)
