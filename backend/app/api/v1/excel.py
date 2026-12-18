from __future__ import annotations

import hashlib
import json
import uuid
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_roles
from app.models.enums import BatchStatus, SourceCategory, UserRole
from app.models.excel import ExcelMappingTemplate, ExternalExcelRecord, UploadedExcelBatch
from app.models.period import ReportingPeriod
from app.models.user import User
from app.schemas.excel import BatchRead, FieldCatalog, StagedRecordRead, TemplateRead, WorkbookInspect
from app.services.excel_ingest import CANONICAL_FIELDS, REQUIRED_FIELDS, load_table, parse_mapped_rows, preview_rows, suggest_header_row
from app.services.excel_templates import build_template_workbook

router = APIRouter(prefix="/excel", tags=["excel"])

READ_ROLES = (UserRole.ADMIN, UserRole.REVIEWER_L1, UserRole.PROJECT_MANAGER)
MAX_BYTES = 10 * 1024 * 1024


def _suffix(filename: str) -> str:
    return filename.lower().rsplit(".", 1)[-1] if "." in filename else ""


async def _read_upload(file: UploadFile) -> tuple[str, bytes]:
    filename = file.filename or "unggahan.xlsx"
    if _suffix(filename) not in {"xlsx", "csv"}:
        raise HTTPException(status_code=400, detail="Gunakan berkas .xlsx atau .csv")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Berkas kosong")
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="Berkas melebihi 10 MB")
    return filename, content


def _parse_map(raw: str) -> dict[str, str]:
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="Pemetaan kolom bukan JSON yang valid") from exc
    if not isinstance(loaded, dict) or any(not isinstance(key, str) or not isinstance(value, str) for key, value in loaded.items()):
        raise HTTPException(status_code=422, detail="Pemetaan kolom harus berupa objek teks")
    return {key: value for key, value in loaded.items() if value.strip()}


async def _batch_payload(db: AsyncSession, batch: UploadedExcelBatch, include_records: bool) -> BatchRead:
    template = await db.get(ExcelMappingTemplate, batch.template_id)
    records = list(
        await db.scalars(select(ExternalExcelRecord).where(ExternalExcelRecord.batch_id == batch.id))
    )
    valid_count = sum(1 for record in records if record.is_valid)
    staged: list[StagedRecordRead] = []
    if include_records:
        user_ids = {record.user_id for record in records if record.user_id is not None}
        users = list(await db.scalars(select(User).where(User.id.in_(user_ids)))) if user_ids else []
        by_id = {user.id: user for user in users}
        for record in records:
            owner = by_id.get(record.user_id) if record.user_id else None
            code_from_error = None
            if owner is None and record.parse_error and "pegawai " in record.parse_error:
                code_from_error = record.parse_error.split("pegawai ", 1)[1].split(" ", 1)[0]
            staged.append(
                StagedRecordRead(
                    id=record.id,
                    employee_code=owner.employee_code if owner is not None else code_from_error,
                    full_name=None if owner is None else owner.full_name,
                    record_date=record.record_date,
                    raw_status=record.raw_status,
                    clock_in=record.clock_in,
                    clock_out=record.clock_out,
                    overtime_hours=record.overtime_hours,
                    reference_no=record.reference_no,
                    notes=record.notes,
                    is_valid=record.is_valid,
                    parse_error=record.parse_error,
                )
            )
    return BatchRead(
        id=batch.id,
        period_id=batch.period_id,
        source_category=batch.source_category,
        file_name=batch.file_name,
        status=batch.status,
        template_name="" if template is None else template.name,
        valid_count=valid_count,
        invalid_count=len(records) - valid_count,
        records=staged,
    )


@router.get("/fields", response_model=FieldCatalog)
async def field_catalog(_: User = Depends(require_roles(*READ_ROLES))) -> FieldCatalog:
    return FieldCatalog(
        fields=CANONICAL_FIELDS,
        required={key: sorted(value) for key, value in REQUIRED_FIELDS.items()},
    )


@router.get("/export/{source_category}")
async def export_template(
    source_category: SourceCategory,
    _: User = Depends(require_roles(*READ_ROLES)),
) -> Response:
    filename = f"{source_category.value}.xlsx"
    return Response(
        content=build_template_workbook(source_category),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/templates", response_model=list[TemplateRead])
async def list_templates(
    source_category: Optional[SourceCategory] = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles(*READ_ROLES)),
) -> list[ExcelMappingTemplate]:
    stmt = select(ExcelMappingTemplate).order_by(ExcelMappingTemplate.name)
    if source_category is not None:
        stmt = stmt.where(ExcelMappingTemplate.source_category == source_category)
    return list(await db.scalars(stmt))


@router.post("/inspect", response_model=WorkbookInspect)
async def inspect_workbook(
    file: UploadFile = File(...),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> WorkbookInspect:
    filename, content = await _read_upload(file)
    try:
        rows = load_table(content, filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not rows:
        raise HTTPException(status_code=400, detail="Berkas tidak berisi baris")
    return WorkbookInspect(
        file_name=filename,
        row_count=len(rows),
        preview=preview_rows(rows),
        suggested_header_row=suggest_header_row(rows),
    )


@router.post("/stage", response_model=BatchRead, status_code=201)
async def stage_workbook(
    period_id: UUID = Form(...),
    source_category: SourceCategory = Form(...),
    header_row_index: int = Form(...),
    column_map: str = Form(...),
    template_name: str = Form(""),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(require_roles(UserRole.ADMIN)),
) -> BatchRead:
    period = await db.get(ReportingPeriod, period_id)
    if period is None:
        raise HTTPException(status_code=404, detail="Periode tidak ditemukan")
    filename, content = await _read_upload(file)
    mapping = _parse_map(column_map)
    try:
        rows = load_table(content, filename)
        users = list(await db.scalars(select(User)))
        parsed = parse_mapped_rows(
            rows,
            header_row_index,
            mapping,
            source_category.value,
            {user.employee_code.upper(): user.id for user in users},
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not parsed:
        raise HTTPException(status_code=422, detail="Tidak ada baris data di bawah header")

    template = ExcelMappingTemplate(
        id=uuid.uuid4(),
        name=(template_name.strip() or filename.rsplit(".", 1)[0])[:160],
        source_category=source_category,
        column_map_json=mapping,
        header_row_index=header_row_index,
    )
    batch = UploadedExcelBatch(
        id=uuid.uuid4(),
        period_id=period.id,
        template_id=template.id,
        source_category=source_category,
        file_name=filename,
        file_hash=hashlib.sha256(content).hexdigest(),
        status=BatchStatus.STAGED,
        uploaded_by=actor.id,
    )
    db.add(template)
    db.add(batch)
    for row in parsed:
        db.add(
            ExternalExcelRecord(
                batch_id=batch.id,
                user_id=row.user_id,
                record_date=row.record_date,
                source_category=source_category,
                raw_status=row.raw_status,
                clock_in=row.clock_in,
                clock_out=row.clock_out,
                overtime_hours=row.overtime_hours,
                reference_no=row.reference_no,
                notes=row.notes,
                is_valid=row.is_valid,
                parse_error=row.parse_error,
            )
        )
    await db.commit()
    return await _batch_payload(db, batch, include_records=True)


@router.get("/batches", response_model=list[BatchRead])
async def list_batches(
    period_id: Optional[UUID] = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles(*READ_ROLES)),
) -> list[BatchRead]:
    stmt = select(UploadedExcelBatch).order_by(UploadedExcelBatch.created_at.desc())
    if period_id is not None:
        stmt = stmt.where(UploadedExcelBatch.period_id == period_id)
    batches = list(await db.scalars(stmt))
    return [await _batch_payload(db, batch, include_records=False) for batch in batches]


@router.get("/batches/{batch_id}", response_model=BatchRead)
async def get_batch(
    batch_id: UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles(*READ_ROLES)),
) -> BatchRead:
    batch = await db.get(UploadedExcelBatch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Batch tidak ditemukan")
    return await _batch_payload(db, batch, include_records=True)


@router.post("/batches/{batch_id}/commit", response_model=BatchRead)
async def commit_batch(
    batch_id: UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> BatchRead:
    batch = await db.get(UploadedExcelBatch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Batch tidak ditemukan")
    if batch.status == BatchStatus.COMMITTED:
        raise HTTPException(status_code=409, detail="Batch ini sudah dikomit")
    invalid_count = await db.scalar(
        select(func.count())
        .select_from(ExternalExcelRecord)
        .where(ExternalExcelRecord.batch_id == batch.id, ExternalExcelRecord.is_valid.is_(False))
    )
    if invalid_count:
        raise HTTPException(
            status_code=422,
            detail=f"Masih ada {invalid_count} baris tidak valid. Perbaiki pemetaan atau berkas sebelum komit.",
        )
    batch.status = BatchStatus.COMMITTED
    await db.commit()
    return await _batch_payload(db, batch, include_records=True)


@router.delete("/batches/{batch_id}", status_code=204)
async def discard_batch(
    batch_id: UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> None:
    batch = await db.get(UploadedExcelBatch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Batch tidak ditemukan")
    if batch.status != BatchStatus.STAGED:
        raise HTTPException(status_code=409, detail="Batch yang sudah dikomit tidak dapat dihapus")
    await db.delete(batch)
    await db.commit()
