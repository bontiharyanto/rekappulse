"""Idempotent development seed: roles, sample period, and one draft report."""

import asyncio
import uuid
from datetime import date

from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.enums import PeriodStatus, ReportStatus, UserRole
from app.models.period import ReportingPeriod
from app.models.report import MonthlyReport
from app.models.user import User

DEV_PASSWORD = "RekapPulse!2026"
NAMESPACE = uuid.uuid5(uuid.NAMESPACE_DNS, "rekappulse.id")

USERS = (
    ("ADM001", "Admin Rekap", "admin@rekappulse.id", UserRole.ADMIN, "Admin Sistem", "SDM"),
    ("REV001", "Dewi Lestari", "reviewer@rekappulse.id", UserRole.REVIEWER_L1, "Reviewer Level 1", "SDM"),
    ("PM001", "Budi Santoso", "pm@rekappulse.id", UserRole.PROJECT_MANAGER, "Project Manager", "Proyek"),
    ("EMP001", "Andi Pratama", "andi@rekappulse.id", UserRole.PERSONNEL, "Analis Personel", "Operasi"),
    ("EMP002", "Siti Rahma", "siti@rekappulse.id", UserRole.PERSONNEL, "Staf Operasional", "Operasi"),
)


def stable_id(name: str) -> uuid.UUID:
    return uuid.uuid5(NAMESPACE, name)


async def seed() -> None:
    if settings.app_env == "production":
        print("Seed skipped because APP_ENV=production")
        return

    async with SessionLocal() as session:
        existing = await session.scalar(select(User).where(User.email == "admin@rekappulse.id"))
        if existing is not None:
            print("Seed already present")
            return

        password_hash = hash_password(DEV_PASSWORD)
        for code, full_name, email, role, job_title, division in USERS:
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

        period = ReportingPeriod(
            id=stable_id("period-2026-09"),
            name="10 September - 9 Oktober 2026",
            start_date=date(2026, 9, 10),
            end_date=date(2026, 10, 9),
            status=PeriodStatus.OPEN,
            holidays_json=["2026-09-28"],
        )
        session.add(period)
        session.add(
            MonthlyReport(
                id=stable_id("report-andi-2026-09"),
                user_id=stable_id("andi@rekappulse.id"),
                period_id=period.id,
                status=ReportStatus.DRAFT,
            )
        )
        await session.commit()
        print("Seeded development users, the September–October 2026 period, and Andi's draft report")


def main() -> None:
    asyncio.run(seed())


if __name__ == "__main__":
    main()
