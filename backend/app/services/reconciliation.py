"""Deterministic attendance, leave, overtime, travel, and weight checks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
from uuid import UUID

from app.models.enums import DayStatus, FlagSeverity, SourceCategory

ATTENDANCE_MISMATCH = "ATTENDANCE_MISMATCH"
LEAVE_CONFLICT = "LEAVE_CONFLICT"
OVERTIME_UNVERIFIED = "OVERTIME_UNVERIFIED"
PDDN_MISMATCH = "PDDN_MISMATCH"
WEIGHT_SUM_INVALID = "WEIGHT_SUM_INVALID"

CLOCK_TOLERANCE = timedelta(minutes=15)
WEIGHT_TARGET = Decimal("100.00")
WORK_STATUSES = {DayStatus.WFO.value, DayStatus.WFH.value, DayStatus.PDDN.value}

STATUS_ALIASES = {
    "WFO": DayStatus.WFO.value,
    "HADIR": DayStatus.WFO.value,
    "OFFICE": DayStatus.WFO.value,
    "KANTOR": DayStatus.WFO.value,
    "WFH": DayStatus.WFH.value,
    "PDDN": DayStatus.PDDN.value,
    "DINAS": DayStatus.PDDN.value,
    "CUTI": DayStatus.CUTI.value,
    "SAKIT": DayStatus.SAKIT.value,
    "LIBUR": DayStatus.LIBUR.value,
    "OFF": DayStatus.LIBUR.value,
}


@dataclass(frozen=True)
class DailyFact:
    id: UUID
    log_date: date
    day_status: str
    clock_in: Optional[time]
    clock_out: Optional[time]
    overtime_hours: Decimal
    daily_activity_notes: str


@dataclass(frozen=True)
class ExternalFact:
    source_category: str
    record_date: date
    raw_status: Optional[str] = None
    clock_in: Optional[time] = None
    clock_out: Optional[time] = None
    overtime_hours: Optional[Decimal] = None
    reference_no: Optional[str] = None
    notes: Optional[str] = None


@dataclass(frozen=True)
class FlagDraft:
    rule_code: str
    severity: str
    message: str
    daily_log_id: Optional[UUID] = None


def canonical_status(raw_status: Optional[str]) -> Optional[str]:
    if raw_status is None:
        return None
    key = raw_status.strip().upper()
    if not key:
        return None
    return STATUS_ALIASES.get(key, key)


def clocks_differ(left: Optional[time], right: Optional[time]) -> bool:
    if left is None and right is None:
        return False
    if left is None or right is None:
        return True
    base = date(2000, 1, 1)
    delta = abs(datetime.combine(base, left) - datetime.combine(base, right))
    return delta > CLOCK_TOLERANCE


def weight_total(weights: list[Decimal]) -> Decimal:
    total = sum((Decimal(weight) for weight in weights), Decimal("0"))
    return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def weight_is_valid(weights: list[Decimal]) -> bool:
    return weight_total(weights) == WEIGHT_TARGET


def _index(records: list[ExternalFact]) -> dict[tuple[str, date], ExternalFact]:
    indexed: dict[tuple[str, date], ExternalFact] = {}
    for record in records:
        indexed[(record.source_category, record.record_date)] = record
    return indexed


def _needs_overtime_proof(log: DailyFact, holidays: set[date]) -> bool:
    if log.overtime_hours > 0:
        return True
    off_calendar = log.log_date.weekday() >= 5 or log.log_date in holidays or log.day_status == DayStatus.LIBUR.value
    worked = log.day_status in WORK_STATUSES or log.clock_in is not None
    return off_calendar and worked


def _lembur_message(log: DailyFact, form: Optional[ExternalFact]) -> Optional[str]:
    reasons: list[str] = []
    if not log.daily_activity_notes.strip():
        reasons.append("catatan kegiatan kosong")
    if form is None:
        reasons.append("form lembur tidak ditemukan")
    elif form.overtime_hours is not None and abs(form.overtime_hours - log.overtime_hours) > Decimal("0.01"):
        reasons.append("jam lembur tidak sama dengan form lembur")
    if not reasons:
        return None
    return "Lembur belum terverifikasi: " + ", ".join(reasons) + "."


def evaluate_report(
    daily_logs: list[DailyFact],
    external_records: list[ExternalFact],
    assignment_weights: list[Decimal],
    holidays: list[date],
) -> list[FlagDraft]:
    """Return flags in a stable order. Later external rows for the same date replace earlier ones."""

    flags: list[FlagDraft] = []
    by_key = _index(external_records)
    logs_by_date = {log.log_date: log for log in daily_logs}
    holiday_set = set(holidays)

    for log in daily_logs:
        attendance = by_key.get((SourceCategory.ABSENSI.value, log.log_date))
        if attendance is not None:
            expected = canonical_status(attendance.raw_status)
            status_differs = expected is not None and expected != log.day_status
            clock_in_differs = clocks_differ(log.clock_in, attendance.clock_in)
            clock_out_differs = clocks_differ(log.clock_out, attendance.clock_out)
            if status_differs or clock_in_differs or clock_out_differs:
                parts: list[str] = []
                if status_differs:
                    parts.append(f"status {log.day_status} tidak sama dengan absensi {expected}")
                if clock_in_differs:
                    parts.append("jam masuk selisih lebih dari 15 menit")
                if clock_out_differs:
                    parts.append("jam pulang selisih lebih dari 15 menit")
                flags.append(
                    FlagDraft(
                        rule_code=ATTENDANCE_MISMATCH,
                        severity=FlagSeverity.WARNING.value,
                        message="Absensi tidak cocok: " + ", ".join(parts) + ".",
                        daily_log_id=log.id,
                    )
                )

        if (SourceCategory.CUTI_SAKIT.value, log.log_date) in by_key:
            if log.day_status in WORK_STATUSES or log.overtime_hours > 0:
                flags.append(
                    FlagDraft(
                        rule_code=LEAVE_CONFLICT,
                        severity=FlagSeverity.CRITICAL.value,
                        message="Tanggal ini tercatat cuti atau sakit, tetapi laporan mengisi kerja atau lembur.",
                        daily_log_id=log.id,
                    )
                )

        if _needs_overtime_proof(log, holiday_set):
            message = _lembur_message(log, by_key.get((SourceCategory.FORM_LEMBUR.value, log.log_date)))
            if message is not None:
                flags.append(
                    FlagDraft(
                        rule_code=OVERTIME_UNVERIFIED,
                        severity=FlagSeverity.WARNING.value,
                        message=message,
                        daily_log_id=log.id,
                    )
                )

    for (category, record_date), _record in by_key.items():
        if category != SourceCategory.FORM_PDDN.value:
            continue
        log = logs_by_date.get(record_date)
        if log is None or log.day_status != DayStatus.PDDN.value:
            actual = "tidak ada log harian" if log is None else log.day_status
            flags.append(
                FlagDraft(
                    rule_code=PDDN_MISMATCH,
                    severity=FlagSeverity.WARNING.value,
                    message=f"Form perjalanan dinas ada pada {record_date.isoformat()}, tetapi status harian {actual}.",
                    daily_log_id=None if log is None else log.id,
                )
            )

    total = weight_total(assignment_weights)
    if total != WEIGHT_TARGET:
        flags.append(
            FlagDraft(
                rule_code=WEIGHT_SUM_INVALID,
                severity=FlagSeverity.CRITICAL.value,
                message=f"Total bobot penugasan harus 100. Saat ini {total}.",
            )
        )
    return flags


def flags_to_insert(drafts: list[FlagDraft], existing_keys: set[tuple[str, Optional[UUID]]]) -> list[FlagDraft]:
    return [draft for draft in drafts if (draft.rule_code, draft.daily_log_id) not in existing_keys]
