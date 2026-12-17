from __future__ import annotations

from typing import Optional

import uuid
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, Time, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPrimaryKeyMixin
from app.models.enums import BatchStatus, SourceCategory, batch_status_enum, source_category_enum


class ExcelMappingTemplate(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "excel_mapping_templates"
    __table_args__ = (CheckConstraint("header_row_index >= 0", name="ck_excel_mapping_templates_header_row"),)

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_category: Mapped[SourceCategory] = mapped_column(source_category_enum, nullable=False)
    column_map_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    header_row_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")

    batches: Mapped[list["UploadedExcelBatch"]] = relationship(back_populates="template", lazy="raise")


class UploadedExcelBatch(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "uploaded_excel_batches"

    period_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("reporting_periods.id"), nullable=False)
    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("excel_mapping_templates.id"),
        nullable=False,
    )
    source_category: Mapped[SourceCategory] = mapped_column(source_category_enum, nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[BatchStatus] = mapped_column(
        batch_status_enum,
        nullable=False,
        default=BatchStatus.STAGED,
        server_default=BatchStatus.STAGED.value,
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    period: Mapped["ReportingPeriod"] = relationship(back_populates="batches", lazy="raise")
    template: Mapped[ExcelMappingTemplate] = relationship(back_populates="batches", lazy="raise")
    uploader: Mapped["User"] = relationship(back_populates="uploaded_batches", lazy="raise")
    records: Mapped[list["ExternalExcelRecord"]] = relationship(
        back_populates="batch",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="raise",
    )


class ExternalExcelRecord(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "external_excel_records"

    batch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("uploaded_excel_batches.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    record_date: Mapped[Optional[date]] = mapped_column(Date)
    source_category: Mapped[SourceCategory] = mapped_column(source_category_enum, nullable=False)
    raw_status: Mapped[Optional[str]] = mapped_column(String(64))
    clock_in: Mapped[Optional[time]] = mapped_column(Time)
    clock_out: Mapped[Optional[time]] = mapped_column(Time)
    overtime_hours: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2))
    reference_no: Mapped[Optional[str]] = mapped_column(String(64))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    is_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    parse_error: Mapped[Optional[str]] = mapped_column(Text)

    batch: Mapped[UploadedExcelBatch] = relationship(back_populates="records", lazy="raise")
    user: Mapped[Optional["User"]] = relationship(back_populates="excel_records", lazy="raise")
