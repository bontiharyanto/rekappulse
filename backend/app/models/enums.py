import enum

from sqlalchemy import Enum


class UserRole(str, enum.Enum):
    PERSONNEL = "PERSONNEL"
    ADMIN = "ADMIN"
    REVIEWER_L1 = "REVIEWER_L1"
    PROJECT_MANAGER = "PROJECT_MANAGER"


class PeriodStatus(str, enum.Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"


class ReportStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    NEED_REVISION = "NEED_REVISION"
    REVIEWED_L1 = "REVIEWED_L1"
    APPROVED = "APPROVED"


class TaskType(str, enum.Enum):
    P = "P"
    A = "A"
    R = "R"


class AssignmentStatus(str, enum.Enum):
    DONE = "DONE"
    AS = "AS"
    OS = "OS"
    BS = "BS"
    NS = "NS"


class DayStatus(str, enum.Enum):
    WFO = "WFO"
    WFH = "WFH"
    PDDN = "PDDN"
    CUTI = "CUTI"
    SAKIT = "SAKIT"
    LIBUR = "LIBUR"


class SourceCategory(str, enum.Enum):
    ABSENSI = "ABSENSI"
    CUTI_SAKIT = "CUTI_SAKIT"
    FORM_LEMBUR = "FORM_LEMBUR"
    FORM_PDDN = "FORM_PDDN"


class BatchStatus(str, enum.Enum):
    STAGED = "STAGED"
    COMMITTED = "COMMITTED"


class FlagSeverity(str, enum.Enum):
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class ApprovalAction(str, enum.Enum):
    SUBMIT = "SUBMIT"
    REQUEST_REVISION = "REQUEST_REVISION"
    APPROVE_L1 = "APPROVE_L1"
    APPROVE_FINAL = "APPROVE_FINAL"


def pg_enum(enum_cls: type[enum.Enum], name: str) -> Enum:
    return Enum(
        enum_cls,
        name=name,
        native_enum=True,
        values_callable=lambda members: [member.value for member in members],
    )


user_role_enum = pg_enum(UserRole, "user_role")
period_status_enum = pg_enum(PeriodStatus, "period_status")
report_status_enum = pg_enum(ReportStatus, "report_status")
task_type_enum = pg_enum(TaskType, "task_type")
assignment_status_enum = pg_enum(AssignmentStatus, "assignment_status")
day_status_enum = pg_enum(DayStatus, "day_status")
source_category_enum = pg_enum(SourceCategory, "source_category")
batch_status_enum = pg_enum(BatchStatus, "batch_status")
flag_severity_enum = pg_enum(FlagSeverity, "flag_severity")
approval_action_enum = pg_enum(ApprovalAction, "approval_action")
