from __future__ import annotations

from typing import Optional

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.enums import PeriodStatus, UserRole
from app.models.period import ReportingPeriod
from app.models.user import User
from app.schemas.period import PeriodCreate, PeriodRead, PeriodUpdate

router = APIRouter(prefix="/periods", tags=["periods"])


def normalize_holidays(days: list[date]) -> list[str]:
    return sorted({day.isoformat() for day in days})


@router.get("", response_model=list[PeriodRead])
async def list_periods(
    status: Optional[PeriodStatus] = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[ReportingPeriod]:
    stmt = select(ReportingPeriod).order_by(ReportingPeriod.start_date.desc())
    if status is not None:
        stmt = stmt.where(ReportingPeriod.status == status)
    result = await db.scalars(stmt)
    return list(result)


@router.post("", response_model=PeriodRead, status_code=201)
async def create_period(
    payload: PeriodCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> ReportingPeriod:
    existing = await db.scalar(select(ReportingPeriod).where(ReportingPeriod.name == payload.name.strip()))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Nama periode sudah digunakan")

    period = ReportingPeriod(
        name=payload.name.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        status=payload.status,
        holidays_json=normalize_holidays(payload.holidays),
    )
    db.add(period)
    await db.commit()
    await db.refresh(period)
    return period


@router.patch("/{period_id}", response_model=PeriodRead)
async def update_period(
    period_id: UUID,
    payload: PeriodUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> ReportingPeriod:
    period = await db.get(ReportingPeriod, period_id)
    if period is None:
        raise HTTPException(status_code=404, detail="Periode tidak ditemukan")

    changes = payload.model_dump(exclude_unset=True)
    if "name" in changes:
        name = changes["name"].strip()
        clash = await db.scalar(
            select(ReportingPeriod).where(ReportingPeriod.name == name, ReportingPeriod.id != period.id)
        )
        if clash is not None:
            raise HTTPException(status_code=409, detail="Nama periode sudah digunakan")
        period.name = name

    start = changes.get("start_date", period.start_date)
    end = changes.get("end_date", period.end_date)
    if end < start:
        raise HTTPException(status_code=422, detail="Tanggal selesai harus sama atau setelah tanggal mulai")
    period.start_date = start
    period.end_date = end

    if "status" in changes:
        period.status = changes["status"]
    if "holidays" in changes:
        period.holidays_json = normalize_holidays(changes["holidays"])

    await db.commit()
    await db.refresh(period)
    return period
