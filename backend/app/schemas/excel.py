from __future__ import annotations

from datetime import date, time
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import BatchStatus, FlagSeverity, SourceCategory


class FlagRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    report_id: UUID
    daily_log_id: Optional[UUID]
    rule_code: str
    severity: FlagSeverity
    message: str
    is_resolved: bool
    personnel_clarification: Optional[str]


class WorkbookInspect(BaseModel):
    file_name: str
    row_count: int
    preview: list[list[str]]
    suggested_header_row: int


class FieldCatalog(BaseModel):
    fields: dict[str, list[str]]
    required: dict[str, list[str]]


class StagedRecordRead(BaseModel):
    id: UUID
    employee_code: Optional[str]
    full_name: Optional[str]
    record_date: Optional[date]
    raw_status: Optional[str]
    clock_in: Optional[time]
    clock_out: Optional[time]
    overtime_hours: Optional[Decimal]
    reference_no: Optional[str]
    notes: Optional[str]
    is_valid: bool
    parse_error: Optional[str]


class BatchRead(BaseModel):
    id: UUID
    period_id: UUID
    source_category: SourceCategory
    file_name: str
    status: BatchStatus
    template_name: str
    valid_count: int
    invalid_count: int
    records: list[StagedRecordRead] = Field(default_factory=list)


class TemplateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    source_category: SourceCategory
    column_map_json: dict
    header_row_index: int
