"""Development seed for the 10 September–9 Oktober 2026 reporting window.

Re-running is safe: existing users, the period, and sample rows are left in place.
Sample rows are skipped once their stable ids already exist. Reconciliation flags
are refreshed from those rows.
"""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from datetime import date, time, timedelta
from decimal import Decimal
from typing import Optional, Union

from sqlalchemy import func, select

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.enums import (
    AssignmentStatus,
    BatchStatus,
    DayStatus,
    PeriodStatus,
    ReportStatus,
    SourceCategory,
    TaskType,
    UserRole,
)
from app.models.excel import ExcelMappingTemplate, ExternalExcelRecord, UploadedExcelBatch
from app.models.period import ReportingPeriod
from app.models.report import DailyLog, MonthlyReport, ReportAssignment
from app.models.user import User
from app.services.report_checks import refresh_flags

DEV_PASSWORD = "RekapPulse!2026"
NAMESPACE = uuid.uuid5(uuid.NAMESPACE_DNS, "rekappulse.id")
PERIOD_START = date(2026, 9, 10)
PERIOD_END = date(2026, 10, 9)
HOLIDAY = date(2026, 9, 28)

USERS = (
    ("ADM001", "Admin Rekap", "admin@rekappulse.id", UserRole.ADMIN, "Admin Sistem", "SDM"),
    ("REV001", "Dewi Lestari", "reviewer@rekappulse.id", UserRole.REVIEWER_L1, "Reviewer Level 1", "SDM"),
    ("PM001", "Budi Santoso", "pm@rekappulse.id", UserRole.PROJECT_MANAGER, "Project Manager", "Proyek"),
    ("EMP001", "Andi Pratama", "andi@rekappulse.id", UserRole.PERSONNEL, "Analis Personel", "Operasi"),
    ("EMP002", "Siti Rahma", "siti@rekappulse.id", UserRole.PERSONNEL, "Staf Operasional", "Operasi"),
)

TEAM = {"DD": "Dewi Lestari", "AD": "Budi Santoso", "M": ["Andi Pratama", "Siti Rahma"]}


def stable_id(name: str) -> uuid.UUID:
    return uuid.uuid5(NAMESPACE, name)


def each_day():
    day = PERIOD_START
    while day <= PERIOD_END:
        yield day
        day += timedelta(days=1)


def schedule(phase: str) -> dict:
    return {
        "-1": {"M1": "plan", "M2": "plan", "M3": "progress", "M4": "progress"},
        "0": {"M1": phase, "M2": phase, "M3": "progress", "M4": "done"},
        "1": {"M1": "plan", "M2": "empty", "M3": "empty", "M4": "empty"},
    }


def _off(day: date) -> bool:
    return day == HOLIDAY or day.weekday() >= 5


async def ensure_users(session) -> None:
    password_hash: Optional[str] = None
    for code, full_name, email, role, job_title, division in USERS:
        existing = await session.scalar(select(User).where(User.email == email))
        if existing is not None:
            continue
        if password_hash is None:
            password_hash = hash_password(DEV_PASSWORD)
        session.add(
            User(
                id=stable_id(email),
                employee_code=code,
                full_name=full_name,
                email=email,
                password_hash=password_hash,
                role=role,
                job_title=job_title,
                division=division,
                is_active=True,
            )
        )


async def ensure_period(session) -> ReportingPeriod:
    name = "10 September - 9 Oktober 2026"
    period = await session.scalar(select(ReportingPeriod).where(ReportingPeriod.name == name))
    if period is not None:
        return period
    period = ReportingPeriod(
        id=stable_id("period-2026-09"),
        name=name,
        start_date=PERIOD_START,
        end_date=PERIOD_END,
        status=PeriodStatus.OPEN,
        holidays_json=[HOLIDAY.isoformat()],
    )
    session.add(period)
    return period


async def user_by_email(session, email: str) -> User:
    user = await session.scalar(select(User).where(User.email == email))
    if user is None:
        raise RuntimeError(f"Pengguna {email} tidak ada setelah seed")
    return user


async def ensure_report(session, email: str, key: str, period: ReportingPeriod) -> MonthlyReport:
    user = await user_by_email(session, email)
    report = await session.scalar(
        select(MonthlyReport).where(MonthlyReport.user_id == user.id, MonthlyReport.period_id == period.id)
    )
    if report is not None:
        return report
    report = MonthlyReport(
        id=stable_id(key),
        user_id=user.id,
        period_id=period.id,
        status=ReportStatus.DRAFT,
    )
    session.add(report)
    return report


def _count(session, model, report_id: uuid.UUID):
    return session.scalar(select(func.count()).select_from(model).where(model.report_id == report_id))


async def _add_assignments(session, report_id: uuid.UUID, rows: list[tuple]) -> None:
    marker = await session.get(ReportAssignment, rows[0][0])
    if marker is not None:
        return
    for assignment_id, task_name, task_type, status_code, weight, phase, activity in rows:
        session.add(
            ReportAssignment(
                id=assignment_id,
                report_id=report_id,
                task_name=task_name,
                task_type=task_type,
                status_code=status_code,
                team_members_json=TEAM,
                schedule_matrix_json=schedule(phase),
                weight_pct=Decimal(weight),
                activity_log=activity,
                issue_resolution="",
                pending_issue_plan="",
            )
        )


async def _add_logs(session, report_id: uuid.UUID, owner: str, overrides: dict) -> None:
    existing = await _count(session, DailyLog, report_id)
    if existing:
        return
    for day in each_day():
        status, clock_in, clock_out, overtime, notes, overtime_start = overrides.get(day, _default_day(day))
        session.add(
            DailyLog(
                id=stable_id(f"log-{owner}-{day.isoformat()}"),
                report_id=report_id,
                log_date=day,
                day_status=status,
                clock_in=clock_in,
                clock_out=clock_out,
                overtime_start=overtime_start,
                overtime_hours=overtime,
                daily_activity_notes=notes,
            )
        )


def _default_day(day: date):
    if _off(day):
        return DayStatus.LIBUR, None, None, Decimal("0"), "", None
    return DayStatus.WFO, time(8, 0), time(17, 0), Decimal("0"), "Pekerjaan rutin sesuai penugasan.", None


async def ensure_andi(session, report: MonthlyReport) -> None:
    await _add_assignments(
        session,
        report.id,
        [
            (
                stable_id("assignment-andi-1"),
                "Rekonsiliasi absensi dan lembur",
                TaskType.P,
                AssignmentStatus.DONE,
                "40",
                "done",
                "Mencocokkan absensi harian dengan berkas sumber periode berjalan.",
            ),
            (
                stable_id("assignment-andi-2"),
                "Jadwal penugasan tim operasi",
                TaskType.A,
                AssignmentStatus.AS,
                "35",
                "progress",
                "Menyusun matriks M1–M4 untuk tiga bulan jendela laporan.",
            ),
            (
                stable_id("assignment-andi-3"),
                "Tindak lanjut isu kehadiran",
                TaskType.R,
                AssignmentStatus.OS,
                "25",
                "issue",
                "Menyiapkan klarifikasi untuk tanggal yang selisih dengan mesin absensi.",
            ),
        ],
    )
    await _add_logs(
        session,
        report.id,
        "andi",
        {
            date(2026, 9, 10): (DayStatus.WFH, time(8, 0), time(17, 0), Decimal("0"), "Kerja dari rumah, rekonsiliasi awal.", None),
            date(2026, 9, 16): (DayStatus.PDDN, time(8, 0), time(17, 0), Decimal("0"), "Perjalanan dinas ke kantor wilayah.", None),
            date(2026, 9, 18): (DayStatus.CUTI, None, None, Decimal("0"), "Cuti tahunan.", None),
            date(2026, 9, 21): (
                DayStatus.WFO,
                time(8, 0),
                time(19, 0),
                Decimal("2"),
                "Tutup laporan mingguan setelah jam kerja.",
                time(17, 0),
            ),
        },
    )


async def ensure_siti(session, report: MonthlyReport) -> None:
    await _add_assignments(
        session,
        report.id,
        [
            (
                stable_id("assignment-siti-1"),
                "Input data operasional harian",
                TaskType.P,
                AssignmentStatus.BS,
                "60",
                "progress",
                "Mengisi log kehadiran dan lembur divisi operasi.",
            ),
            (
                stable_id("assignment-siti-2"),
                "Arsip form lembur dan PDDN",
                TaskType.A,
                AssignmentStatus.NS,
                "30",
                "plan",
                "Mengumpulkan nomor referensi form yang belum lengkap.",
            ),
        ],
    )
    await _add_logs(
        session,
        report.id,
        "siti",
        {
            date(2026, 9, 11): (DayStatus.WFO, time(8, 20), time(17, 0), Decimal("0"), "Masuk mengikuti mesin absensi.", None),
            date(2026, 9, 14): (DayStatus.WFH, time(8, 0), time(17, 0), Decimal("0"), "Mencatat kerja dari rumah.", None),
            date(2026, 9, 15): (DayStatus.WFO, time(8, 0), time(17, 40), Decimal("0"), "Pulang lebih lambat dari absensi.", None),
            date(2026, 9, 16): (DayStatus.WFO, time(8, 0), time(17, 0), Decimal("0"), "Tetap mencatat masuk kantor.", None),
            date(2026, 9, 17): (DayStatus.WFO, time(8, 0), time(20, 0), Decimal("3"), "", time(17, 0)),
            date(2026, 9, 18): (DayStatus.WFO, time(8, 0), time(17, 0), Decimal("0"), "Tidak mengubah status menjadi PDDN.", None),
            date(2026, 9, 19): (DayStatus.WFO, time(8, 0), time(12, 0), Decimal("0"), "", None),
        },
    )


Clock = Union[time, None]


def _excel_day(owner: str, day: date, overrides: dict) -> tuple[str, Clock, Clock]:
    if day in overrides:
        return overrides[day]
    if _off(day):
        return "LIBUR", None, None
    if owner == "andi" and day == date(2026, 9, 10):
        return "WFH", time(8, 0), time(17, 0)
    if owner == "siti" and day == date(2026, 9, 11):
        return "WFO", time(8, 20), time(17, 0)
    return "WFO", time(8, 0), time(17, 0)


async def ensure_excel(session, period: ReportingPeriod) -> None:
    marker = await session.get(UploadedExcelBatch, stable_id("batch-absensi"))
    if marker is not None:
        return

    admin = await user_by_email(session, "admin@rekappulse.id")
    andi = await user_by_email(session, "andi@rekappulse.id")
    siti = await user_by_email(session, "siti@rekappulse.id")
    admin_id = admin.id
    batches = {
        SourceCategory.ABSENSI: ("batch-absensi", "Absensi 10 Sep - 9 Okt 2026.xlsx", "template-absensi"),
        SourceCategory.CUTI_SAKIT: ("batch-cuti", "Cuti Sakit September 2026.xlsx", "template-cuti"),
        SourceCategory.FORM_LEMBUR: ("batch-lembur", "Form Lembur September 2026.xlsx", "template-lembur"),
        SourceCategory.FORM_PDDN: ("batch-pddn", "Form PDDN September 2026.xlsx", "template-pddn"),
    }
    maps = {
        SourceCategory.ABSENSI: {"employee_code": "Kode", "record_date": "Tanggal", "raw_status": "Status", "clock_in": "Masuk", "clock_out": "Pulang"},
        SourceCategory.CUTI_SAKIT: {"employee_code": "Kode", "record_date": "Tanggal", "raw_status": "Status", "reference_no": "Nomor"},
        SourceCategory.FORM_LEMBUR: {"employee_code": "Kode", "record_date": "Tanggal", "overtime_hours": "Jam", "reference_no": "Nomor"},
        SourceCategory.FORM_PDDN: {"employee_code": "Kode", "record_date": "Tanggal", "reference_no": "Nomor", "notes": "Tujuan"},
    }
    batch_ids: dict[SourceCategory, uuid.UUID] = {}
    for category, (key, filename, template_key) in batches.items():
        template_id = stable_id(template_key)
        batch_id = stable_id(key)
        batch_ids[category] = batch_id
        session.add(
            ExcelMappingTemplate(
                id=template_id,
                name=filename.replace(".xlsx", ""),
                source_category=category,
                column_map_json=maps[category],
                header_row_index=0,
            )
        )
        session.add(
            UploadedExcelBatch(
                id=batch_id,
                period_id=period.id,
                template_id=template_id,
                source_category=category,
                file_name=filename,
                file_hash=hashlib.sha256(key.encode()).hexdigest(),
                status=BatchStatus.COMMITTED,
                uploaded_by=admin_id,
            )
        )

    andi_id = andi.id
    siti_id = siti.id
    siti_excel = {
        date(2026, 9, 14): ("WFO", time(8, 0), time(17, 0)),
        date(2026, 9, 15): ("WFO", time(8, 0), time(17, 0)),
        date(2026, 9, 16): ("SAKIT", None, None),
        date(2026, 9, 18): ("WFO", time(8, 0), time(17, 0)),
        date(2026, 9, 19): ("LIBUR", None, None),
    }
    andi_excel = {
        date(2026, 9, 16): ("PDDN", time(8, 0), time(17, 0)),
        date(2026, 9, 18): ("CUTI", None, None),
        date(2026, 9, 21): ("WFO", time(8, 0), time(19, 0)),
    }
    for owner, user_id, overrides in (("andi", andi_id, andi_excel), ("siti", siti_id, siti_excel)):
        for day in each_day():
            raw_status, clock_in, clock_out = _excel_day(owner, day, overrides)
            session.add(
                ExternalExcelRecord(
                    id=stable_id(f"absensi-{owner}-{day.isoformat()}"),
                    batch_id=batch_ids[SourceCategory.ABSENSI],
                    user_id=user_id,
                    record_date=day,
                    source_category=SourceCategory.ABSENSI,
                    raw_status=raw_status,
                    clock_in=clock_in,
                    clock_out=clock_out,
                    is_valid=True,
                )
            )

    extras = [
        (SourceCategory.CUTI_SAKIT, andi_id, date(2026, 9, 18), "CUTI", None, "C-0918", "Cuti tahunan"),
        (SourceCategory.CUTI_SAKIT, siti_id, date(2026, 9, 16), "SAKIT", None, "S-0916", "Sakit"),
        (SourceCategory.FORM_LEMBUR, andi_id, date(2026, 9, 21), None, Decimal("2"), "LB-0921", "Tutup laporan mingguan"),
        (SourceCategory.FORM_LEMBUR, siti_id, date(2026, 9, 17), None, Decimal("1"), "LB-0917", "Jam form tidak sama dengan log"),
        (SourceCategory.FORM_PDDN, andi_id, date(2026, 9, 16), None, None, "PD-0916", "Kantor wilayah"),
        (SourceCategory.FORM_PDDN, siti_id, date(2026, 9, 18), None, None, "PD-0918", "Kantor wilayah"),
    ]
    for category, user_id, day, raw_status, hours, reference, notes in extras:
        session.add(
            ExternalExcelRecord(
                id=stable_id(f"{category.value.lower()}-{user_id}-{day.isoformat()}"),
                batch_id=batch_ids[category],
                user_id=user_id,
                record_date=day,
                source_category=category,
                raw_status=raw_status,
                overtime_hours=hours,
                reference_no=reference,
                notes=notes,
                is_valid=True,
            )
        )


async def seed() -> None:
    if settings.app_env == "production":
        print("Seed skipped because APP_ENV=production")
        return

    async with SessionLocal() as session:
        await ensure_users(session)
        period = await ensure_period(session)
        andi = await ensure_report(session, "andi@rekappulse.id", "report-andi-2026-09", period)
        siti = await ensure_report(session, "siti@rekappulse.id", "report-siti-2026-09", period)
        await session.flush()
        await ensure_andi(session, andi)
        await ensure_siti(session, siti)
        await ensure_excel(session, period)
        await session.flush()
        await refresh_flags(session, andi)
        await refresh_flags(session, siti)
        await session.commit()
        print("Seed ready: users, period 10 Sep-9 Okt 2026, reports, Excel batches, and reconciliation flags")


def main() -> None:
    asyncio.run(seed())


if __name__ == "__main__":
    main()
