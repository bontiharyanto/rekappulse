from __future__ import annotations

from typing import Optional

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import ReportStatus


class ReportSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    period_id: uuid.UUID
    owner_name: str
    period_name: str
    status: ReportStatus
    submitted_at: Optional[datetime]
    approved_at: Optional[datetime]
    locked_at: Optional[datetime]
