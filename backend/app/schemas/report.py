from __future__ import annotations

from typing import Optional

import uuid
from datetime import date, datetime, time
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import ApprovalAction, AssignmentStatus, DayStatus, FlagSeverity, ReportStatus, TaskType, UserRole
from app.schemas.excel import FlagRead
from app.services.report_editor import parse_schedule, parse_team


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


class DashboardFlag(BaseModel):
    id: uuid.UUID
    rule_code: str
    severity: FlagSeverity
    message: str


class DashboardReportCard(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    owner_name: str
    employee_code: str
    division: str
    period_name: str
    status: ReportStatus
    critical_count: int
    warning_count: int
    flags: list[DashboardFlag]


class DashboardOverview(BaseModel):
    period_name: Optional[str]
    period_start: Optional[date]
    period_end: Optional[date]
    holidays: list[str]
    draft_count: int
    waiting_count: int
    critical_count: int
    warning_count: int
    reports: list[DashboardReportCard]


class AssignmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_name: str
    task_type: TaskType
    status_code: AssignmentStatus
    team_members_json: dict
    schedule_matrix_json: dict
    weight_pct: Decimal
    activity_log: str
    issue_resolution: str
    pending_issue_plan: str


class AssignmentWrite(BaseModel):
    id: Optional[uuid.UUID] = None
    task_name: str = Field(min_length=1, max_length=255)
    task_type: TaskType
    status_code: AssignmentStatus
    team_members_json: dict
    schedule_matrix_json: dict
    weight_pct: Decimal = Field(ge=0, le=100)
    activity_log: str = ""
    issue_resolution: str = ""
    pending_issue_plan: str = ""

    @field_validator("task_name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("Nama tugas wajib diisi")
        return text

    @field_validator("activity_log", "issue_resolution", "pending_issue_plan")
    @classmethod
    def trim_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("team_members_json")
    @classmethod
    def team(cls, value: dict) -> dict:
        return parse_team(value)

    @field_validator("schedule_matrix_json")
    @classmethod
    def schedule(cls, value: dict) -> dict:
        return parse_schedule(value)


class AssignmentReplace(BaseModel):
    assignments: list[AssignmentWrite]


class DailyLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    log_date: date
    day_status: DayStatus
    clock_in: Optional[time]
    clock_out: Optional[time]
    overtime_start: Optional[time]
    overtime_hours: Decimal
    daily_activity_notes: str


class DailyLogUpdate(BaseModel):
    day_status: DayStatus
    clock_in: Optional[time] = None
    clock_out: Optional[time] = None
    overtime_start: Optional[time] = None
    overtime_hours: Decimal = Field(default=Decimal("0"), ge=0, le=24)
    daily_activity_notes: str = ""

    @field_validator("daily_activity_notes")
    @classmethod
    def trim_notes(cls, value: str) -> str:
        return value.strip()


class ClarificationWrite(BaseModel):
    personnel_clarification: str = Field(min_length=1, max_length=2000)

    @field_validator("personnel_clarification")
    @classmethod
    def trim_note(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("Klarifikasi tidak boleh kosong")
        return text


class ResolveFlagWrite(BaseModel):
    is_resolved: bool


class ReportDetail(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    period_id: uuid.UUID
    owner_name: str
    employee_code: str
    division: str
    job_title: str
    period_name: str
    period_start: date
    period_end: date
    holidays: list[str]
    status: ReportStatus
    editable: bool
    can_clarify: bool
    can_resolve: bool
    weight_total: Decimal
    assignments: list[AssignmentRead]
    daily_logs: list[DailyLogRead]
    flags: list[FlagRead]


class ApprovalDecision(BaseModel):
    action: ApprovalAction
    comment: str = ""
    line_item_ref: Optional[str] = Field(default=None, max_length=120)

    @field_validator("comment")
    @classmethod
    def trim_comment(cls, value: str) -> str:
        return value.strip()

    @field_validator("line_item_ref")
    @classmethod
    def trim_ref(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        text = value.strip()
        return text or None


class ApprovalEventRead(BaseModel):
    id: uuid.UUID
    step_level: int
    action: ApprovalAction
    comment: Optional[str]
    line_item_ref: Optional[str]
    created_at: datetime
    actor_name: str
    actor_role: UserRole


class AuditEventRead(BaseModel):
    id: uuid.UUID
    entity_name: str
    changed_at: datetime
    actor_name: Optional[str]
    old_value_json: Optional[dict]
    new_value_json: Optional[dict]


class TeamMemberRead(BaseModel):
    report_id: uuid.UUID
    employee_code: str
    full_name: str
    division: str
    job_title: str
    status: ReportStatus
    wfo: int
    wfh: int
    pddn: int
    cuti: int
    sakit: int
    libur: int
    overtime_hours: Decimal
    open_critical: int
    open_warning: int


class TeamSummaryRead(BaseModel):
    period_name: str
    period_start: date
    period_end: date
    members: list[TeamMemberRead]


class DecisionResult(BaseModel):
    report_id: uuid.UUID
    status: ReportStatus
    approved_at: Optional[datetime]
    locked_at: Optional[datetime]
