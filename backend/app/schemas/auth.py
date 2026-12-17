from __future__ import annotations

from typing import Optional

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import UserRole


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    employee_code: str
    full_name: str
    email: EmailStr
    role: UserRole
    job_title: str
    division: str
    is_active: bool
    created_at: datetime


class UserCreate(BaseModel):
    employee_code: str = Field(min_length=2, max_length=32, pattern=r"^[A-Za-z0-9._-]+$")
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: UserRole
    job_title: str = Field(min_length=2, max_length=120)
    division: str = Field(min_length=2, max_length=120)


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    role: Optional[UserRole] = None
    job_title: Optional[str] = Field(default=None, min_length=2, max_length=120)
    division: Optional[str] = Field(default=None, min_length=2, max_length=120)
    is_active: Optional[bool] = None
