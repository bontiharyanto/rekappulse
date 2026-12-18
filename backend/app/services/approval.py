"""Status transitions for reviewer and project-manager decisions."""

from __future__ import annotations

from dataclasses import dataclass

from app.models.enums import ApprovalAction, ReportStatus, UserRole

_REVIEW = frozenset({UserRole.REVIEWER_L1, UserRole.ADMIN})
_FINAL = frozenset({UserRole.PROJECT_MANAGER, UserRole.ADMIN})


@dataclass(frozen=True)
class PlannedDecision:
    status: ReportStatus
    step_level: int
    locks_report: bool


_TRANSITIONS = {
    (ReportStatus.SUBMITTED, ApprovalAction.APPROVE_L1): PlannedDecision(ReportStatus.REVIEWED_L1, 1, False),
    (ReportStatus.SUBMITTED, ApprovalAction.REQUEST_REVISION): PlannedDecision(ReportStatus.NEED_REVISION, 1, False),
    (ReportStatus.REVIEWED_L1, ApprovalAction.APPROVE_FINAL): PlannedDecision(ReportStatus.APPROVED, 2, True),
    (ReportStatus.REVIEWED_L1, ApprovalAction.REQUEST_REVISION): PlannedDecision(ReportStatus.NEED_REVISION, 2, False),
}

_ROLES = {
    (ReportStatus.SUBMITTED, ApprovalAction.APPROVE_L1): _REVIEW,
    (ReportStatus.SUBMITTED, ApprovalAction.REQUEST_REVISION): _REVIEW,
    (ReportStatus.REVIEWED_L1, ApprovalAction.APPROVE_FINAL): _FINAL,
    (ReportStatus.REVIEWED_L1, ApprovalAction.REQUEST_REVISION): _FINAL,
}


def plan_decision(
    status: ReportStatus,
    role: UserRole,
    action: ApprovalAction,
    comment: str,
    unresolved_critical: int,
) -> PlannedDecision:
    if action == ApprovalAction.SUBMIT:
        raise ValueError("Pengajuan memakai tombol ajukan pada laporan")
    key = (status, action)
    planned = _TRANSITIONS.get(key)
    allowed = _ROLES.get(key, frozenset())
    if planned is None or role not in allowed:
        raise ValueError("Peran Anda tidak dapat melakukan tindakan ini pada status laporan saat ini")
    if action == ApprovalAction.REQUEST_REVISION and not comment.strip():
        raise ValueError("Komentar revisi wajib diisi")
    if action in {ApprovalAction.APPROVE_L1, ApprovalAction.APPROVE_FINAL} and unresolved_critical > 0:
        raise ValueError("Masih ada temuan kritis yang belum ditutup")
    return planned
