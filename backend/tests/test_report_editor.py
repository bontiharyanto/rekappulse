import uuid
from types import SimpleNamespace

import pytest

from app.models.enums import ReportStatus, UserRole
from app.services.report_checks import can_clarify_report, can_edit_report, can_resolve_flag
from app.services.report_editor import parse_schedule, parse_team

SEED_SCHEDULE = {
    "-1": {"M1": "plan", "M2": "plan", "M3": "progress", "M4": "progress"},
    "0": {"M1": "done", "M2": "done", "M3": "progress", "M4": "done"},
    "1": {"M1": "plan", "M2": "empty", "M3": "empty", "M4": "empty"},
}


def test_schedule_keeps_seed_phases():
    parsed = parse_schedule(SEED_SCHEDULE)
    assert parsed["0"]["M1"] == "done"
    assert parsed["1"]["M4"] == "empty"


def test_schedule_rejects_unknown_phase():
    broken = {key: dict(value) for key, value in SEED_SCHEDULE.items()}
    broken["0"]["M2"] = "blocked"
    with pytest.raises(ValueError):
        parse_schedule(broken)


def test_schedule_rejects_missing_month():
    with pytest.raises(ValueError):
        parse_schedule({"0": SEED_SCHEDULE["0"]})


def test_team_accepts_member_list_and_comma_string():
    assert parse_team({"DD": "Dewi", "AD": "Budi", "M": ["Andi", " Siti "]})["M"] == ["Andi", "Siti"]
    assert parse_team({"M": "Andi, Siti"})["DD"] == ""


def test_edit_is_limited_to_draft_owner_or_admin():
    owner_id = uuid.uuid4()
    owner = SimpleNamespace(id=owner_id, role=UserRole.PERSONNEL)
    draft = SimpleNamespace(user_id=owner_id, status=ReportStatus.DRAFT)
    submitted = SimpleNamespace(user_id=owner_id, status=ReportStatus.SUBMITTED)
    assert can_edit_report(owner, draft)
    assert not can_edit_report(owner, submitted)
    reviewer = SimpleNamespace(id=uuid.uuid4(), role=UserRole.REVIEWER_L1)
    assert not can_edit_report(reviewer, draft)
    admin = SimpleNamespace(id=uuid.uuid4(), role=UserRole.ADMIN)
    assert can_edit_report(admin, draft)
    assert can_clarify_report(owner, submitted)
    assert not can_clarify_report(owner, SimpleNamespace(user_id=owner_id, status=ReportStatus.APPROVED))
    assert can_resolve_flag(reviewer)
    assert not can_resolve_flag(owner)
