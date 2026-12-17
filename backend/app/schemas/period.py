from __future__ import annotations

from typing import Optional

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import PeriodStatus


class PeriodCreate(BaseModel):
    name: str = Field(min_length=3, max_length=160)
    start_date: date
    end_date: date
    holidays: list[date] = []
    status: PeriodStatus = PeriodStatus.OPEN

    @model_validator(mode="after")
    def check_range(self) -> "PeriodCreate":
        if self.end_date < self.start_date:
            raise ValueError("Tanggal selesai harus sama atau setelah tanggal mulai")
        return self


class PeriodUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=3, max_length=160)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    holidays: Optional[list[date]] = None
    status: Optional[PeriodStatus] = None


class PeriodRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    start_date: date
    end_date: date
    status: PeriodStatus
    holidays_json: list[str]
    created_at: datetime
    updated_at: datetime
