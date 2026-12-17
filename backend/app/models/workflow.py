from __future__ import annotations

from typing import Optional

import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPrimaryKeyMixin
from app.models.enums import ApprovalAction, FlagSeverity, approval_action_enum, flag_severity_enum


class ReconciliationFlag(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "reconciliation_flags"

    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("monthly_reports.id", ondelete="CASCADE"),
        nullable=False,
    )
    daily_log_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("daily_logs.id", ondelete="CASCADE"),
    )
    rule_code: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[FlagSeverity] = mapped_column(flag_severity_enum, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    personnel_clarification: Mapped[Optional[str]] = mapped_column(Text)
    is_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    resolved_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))

    report: Mapped["MonthlyReport"] = relationship(back_populates="flags", lazy="raise")
    daily_log: Mapped[Optional["DailyLog"]] = relationship(back_populates="flags", lazy="raise")
    resolver: Mapped[Optional["User"]] = relationship(back_populates="resolved_flags", lazy="raise")


class ApprovalLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "approval_logs"
    __table_args__ = (CheckConstraint("step_level >= 1", name="ck_approval_logs_step_level"),)

    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("monthly_reports.id", ondelete="CASCADE"),
        nullable=False,
    )
    step_level: Mapped[int] = mapped_column(Integer, nullable=False)
    actor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    action: Mapped[ApprovalAction] = mapped_column(approval_action_enum, nullable=False)
    comment: Mapped[Optional[str]] = mapped_column(Text)
    line_item_ref: Mapped[Optional[str]] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    report: Mapped["MonthlyReport"] = relationship(back_populates="approval_logs", lazy="raise")
    actor: Mapped["User"] = relationship(back_populates="approval_logs", lazy="raise")


class AuditTrail(UUIDPrimaryKeyMixin, Base):
    """Append-only change record. Database triggers reject UPDATE and DELETE."""

    __tablename__ = "audit_trails"

    entity_name: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    changed_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    old_value_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    new_value_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    actor: Mapped[Optional["User"]] = relationship(back_populates="audit_trails", lazy="raise")
