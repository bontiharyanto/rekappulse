"""Import every model so Alembic and tests see one metadata registry."""

from app.models.base import Base
from app.models.excel import ExcelMappingTemplate, ExternalExcelRecord, UploadedExcelBatch
from app.models.period import ReportingPeriod
from app.models.report import DailyLog, MonthlyReport, ReportAssignment
from sqlalchemy.orm import configure_mappers

from app.models.user import User
from app.models.workflow import ApprovalLog, AuditTrail, ReconciliationFlag

__all__ = [
    "ApprovalLog",
    "AuditTrail",
    "Base",
    "DailyLog",
    "ExcelMappingTemplate",
    "ExternalExcelRecord",
    "MonthlyReport",
    "ReconciliationFlag",
    "ReportAssignment",
    "ReportingPeriod",
    "UploadedExcelBatch",
    "User",
]

configure_mappers()
