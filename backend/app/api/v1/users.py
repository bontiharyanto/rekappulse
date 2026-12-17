from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.security import hash_password
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.auth import UserCreate, UserPublic, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])

PRIVILEGED = (UserRole.ADMIN, UserRole.REVIEWER_L1, UserRole.PROJECT_MANAGER)


@router.get("", response_model=list[UserPublic])
async def list_users(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles(*PRIVILEGED)),
) -> list[User]:
    result = await db.scalars(select(User).order_by(User.full_name))
    return list(result)


@router.post("", response_model=UserPublic, status_code=201)
async def create_user(
    payload: UserCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> User:
    user = User(
        employee_code=payload.employee_code.upper(),
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        job_title=payload.job_title.strip(),
        division=payload.division.strip(),
        is_active=True,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Email atau kode pegawai sudah digunakan") from exc
    await db.refresh(user)
    return user


@router.patch("/{user_id}", response_model=UserPublic)
async def update_user(
    user_id: UUID,
    payload: UserUpdate,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.ADMIN)),
) -> User:
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Pengguna tidak ditemukan")

    changes = payload.model_dump(exclude_unset=True)
    if user.id == actor.id and changes.get("is_active") is False:
        raise HTTPException(status_code=400, detail="Anda tidak dapat menonaktifkan akun sendiri")
    if user.id == actor.id and "role" in changes and changes["role"] != UserRole.ADMIN:
        raise HTTPException(status_code=400, detail="Anda tidak dapat melepas peran admin dari akun sendiri")

    for field, value in changes.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(user, field, value)

    await db.commit()
    await db.refresh(user)
    return user
