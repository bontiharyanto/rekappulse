"""Append-only audit rows. The database rejects later updates and deletes."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.workflow import AuditTrail


def add_audit(
    db: AsyncSession,
    *,
    entity_name: str,
    entity_id: UUID,
    changed_by: Optional[UUID],
    old: Optional[dict],
    new: Optional[dict],
) -> None:
    db.add(
        AuditTrail(
            entity_name=entity_name,
            entity_id=entity_id,
            changed_by=changed_by,
            old_value_json=old,
            new_value_json=new,
        )
    )
