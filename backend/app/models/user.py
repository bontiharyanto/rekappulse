from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import UserRole, user_role_enum


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    employee_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(user_role_enum, nullable=False)
    job_title: Mapped[str] = mapped_column(String(120), nullable=False)
    division: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")

    monthly_reports: Mapped[list["MonthlyReport"]] = relationship(back_populates="user", lazy="raise")
    uploaded_batches: Mapped[list["UploadedExcelBatch"]] = relationship(back_populates="uploader", lazy="raise")
    excel_records: Mapped[list["ExternalExcelRecord"]] = relationship(back_populates="user", lazy="raise")
    resolved_flags: Mapped[list["ReconciliationFlag"]] = relationship(back_populates="resolver", lazy="raise")
    approval_logs: Mapped[list["ApprovalLog"]] = relationship(back_populates="actor", lazy="raise")
    audit_trails: Mapped[list["AuditTrail"]] = relationship(back_populates="actor", lazy="raise")
