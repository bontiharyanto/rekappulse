import uuid
from datetime import date

import jwt
import pytest
from pydantic import ValidationError

from app.core.security import create_access_token, decode_token, hash_password, verify_password
from app.models import Base
from app.schemas.period import PeriodCreate

EXPECTED_TABLES = {
    "users",
    "reporting_periods",
    "monthly_reports",
    "report_assignments",
    "daily_logs",
    "excel_mapping_templates",
    "uploaded_excel_batches",
    "external_excel_records",
    "reconciliation_flags",
    "approval_logs",
    "audit_trails",
}


def test_metadata_covers_domain_tables():
    assert set(Base.metadata.tables) == EXPECTED_TABLES


def test_password_roundtrip():
    hashed = hash_password("RekapPulse!2026")
    assert verify_password("RekapPulse!2026", hashed)
    assert not verify_password("salah", hashed)


def test_access_token_roundtrip():
    user_id = uuid.uuid4()
    token = create_access_token(user_id, "ADMIN")
    payload = decode_token(token)
    assert payload["sub"] == str(user_id)
    assert payload["role"] == "ADMIN"


def test_rejects_tampered_token():
    token = create_access_token(uuid.uuid4(), "PERSONNEL")
    with pytest.raises(jwt.PyJWTError):
        decode_token(token[:-4] + "xxxx")


def test_period_rejects_inverted_dates():
    with pytest.raises(ValidationError):
        PeriodCreate(name="Periode uji", start_date=date(2026, 10, 9), end_date=date(2026, 9, 10))
