"""Read xlsx/csv workbooks and map columns onto canonical reconciliation fields."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Optional
from uuid import UUID

import pandas as pd

from app.models.enums import SourceCategory

CANONICAL_FIELDS: dict[str, list[str]] = {
    SourceCategory.ABSENSI.value: ["employee_code", "record_date", "raw_status", "clock_in", "clock_out"],
    SourceCategory.CUTI_SAKIT.value: ["employee_code", "record_date", "raw_status", "reference_no", "notes"],
    SourceCategory.FORM_LEMBUR.value: ["employee_code", "record_date", "overtime_hours", "reference_no", "notes"],
    SourceCategory.FORM_PDDN.value: ["employee_code", "record_date", "reference_no", "notes"],
}

REQUIRED_FIELDS: dict[str, set[str]] = {
    category: {"employee_code", "record_date"} for category in CANONICAL_FIELDS
}


@dataclass
class ParsedRow:
    employee_code: str
    user_id: Optional[UUID]
    record_date: Optional[date]
    raw_status: Optional[str]
    clock_in: Optional[time]
    clock_out: Optional[time]
    overtime_hours: Optional[Decimal]
    reference_no: Optional[str]
    notes: Optional[str]
    is_valid: bool
    parse_error: Optional[str]


def is_empty(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    if isinstance(value, str) and not value.strip():
        return True
    return False


def stringify(value: object) -> str:
    if is_empty(value):
        return ""
    if isinstance(value, datetime):
        if value.hour or value.minute or value.second:
            return value.strftime("%Y-%m-%d %H:%M")
        return value.strftime("%Y-%m-%d")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time):
        return value.strftime("%H:%M")
    return str(value).strip()


def load_table(content: bytes, filename: str) -> list[list[object]]:
    suffix = filename.lower().rsplit(".", 1)[-1]
    buffer = BytesIO(content)
    if suffix == "csv":
        frame = _read_csv(buffer)
    elif suffix == "xlsx":
        frame = pd.read_excel(buffer, header=None, dtype=object)
    else:
        raise ValueError("Gunakan berkas .xlsx atau .csv")
    frame = frame.dropna(how="all").dropna(axis=1, how="all")
    rows: list[list[object]] = []
    for record in frame.itertuples(index=False, name=None):
        rows.append(list(record))
    return rows


def _read_csv(buffer: BytesIO) -> pd.DataFrame:
    raw = buffer.getvalue()
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return pd.read_csv(BytesIO(raw), header=None, dtype=str, keep_default_na=False, encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("Berkas CSV tidak dapat dibaca")


def suggest_header_row(rows: list[list[object]]) -> int:
    for index, row in enumerate(rows[:15]):
        textual = [stringify(cell) for cell in row if any(char.isalpha() for char in stringify(cell))]
        if len(textual) >= 2:
            return index
    return 0


def preview_rows(rows: list[list[object]], limit: int = 15) -> list[list[str]]:
    preview: list[list[str]] = []
    width = min(12, max((len(row) for row in rows[:limit]), default=0))
    for row in rows[:limit]:
        preview.append([stringify(cell) for cell in row[:width]])
    return preview


def _parse_date(value: object) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return (datetime(1899, 12, 30) + timedelta(days=float(value))).date()
    text = stringify(value)
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(text[:10], fmt).date()
        except ValueError:
            continue
    parsed = pd.to_datetime(text, dayfirst=True, errors="coerce")
    if pd.isna(parsed):
        raise ValueError("tanggal tidak valid")
    return parsed.date()


def _parse_time(value: object) -> Optional[time]:
    if is_empty(value):
        return None
    if isinstance(value, time) and not isinstance(value, datetime):
        return value.replace(microsecond=0)
    if isinstance(value, datetime):
        return value.time().replace(microsecond=0)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        seconds = int(round(float(value) * 86400)) % 86400
        return time(seconds // 3600, (seconds % 3600) // 60)
    text = stringify(value)
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).time()
        except ValueError:
            continue
    raise ValueError("jam tidak valid")


def _parse_hours(value: object) -> Optional[Decimal]:
    if is_empty(value):
        return None
    try:
        hours = Decimal(str(value).strip().replace(",", "."))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("jam lembur tidak valid") from exc
    if hours < 0:
        raise ValueError("jam lembur tidak boleh negatif")
    return hours.quantize(Decimal("0.01"))


def _header_index(headers: list[str], selected: str) -> int:
    target = selected.strip().lower()
    for index, header in enumerate(headers):
        if header.strip().lower() == target:
            return index
    raise ValueError(f"kolom {selected} tidak ada pada baris header")


def parse_mapped_rows(
    rows: list[list[object]],
    header_row_index: int,
    column_map: dict[str, str],
    source_category: str,
    users_by_code: dict[str, UUID],
) -> list[ParsedRow]:
    allowed = CANONICAL_FIELDS.get(source_category)
    if allowed is None:
        raise ValueError("Kategori sumber tidak dikenal")
    unknown = sorted(set(column_map) - set(allowed))
    if unknown:
        raise ValueError("Pemetaan berisi kolom yang tidak dikenal: " + ", ".join(unknown))
    missing = sorted(REQUIRED_FIELDS[source_category] - set(column_map))
    if missing:
        raise ValueError("Pemetaan wajib mengisi: " + ", ".join(missing))
    if header_row_index < 0 or header_row_index >= len(rows):
        raise ValueError("Baris header di luar jangkauan berkas")

    headers = [stringify(cell) for cell in rows[header_row_index]]
    positions = {field: _header_index(headers, header_name) for field, header_name in column_map.items()}
    parsed: list[ParsedRow] = []

    for raw in rows[header_row_index + 1 :]:
        if all(is_empty(cell) for cell in raw):
            continue
        errors: list[str] = []

        def cell(field: str) -> object:
            position = positions.get(field)
            if position is None or position >= len(raw):
                return None
            return raw[position]

        code = stringify(cell("employee_code")).upper()
        if not code:
            errors.append("kode pegawai kosong")

        record_date: Optional[date] = None
        try:
            record_date = _parse_date(cell("record_date"))
        except ValueError as exc:
            errors.append(str(exc))

        raw_status = stringify(cell("raw_status")) or None
        reference_no = stringify(cell("reference_no")) or None
        notes = stringify(cell("notes")) or None
        clock_in = clock_out = None
        overtime_hours = None
        try:
            clock_in = _parse_time(cell("clock_in"))
        except ValueError as exc:
            errors.append(str(exc))
        try:
            clock_out = _parse_time(cell("clock_out"))
        except ValueError as exc:
            errors.append(str(exc))
        try:
            overtime_hours = _parse_hours(cell("overtime_hours"))
        except ValueError as exc:
            errors.append(str(exc))

        user_id = users_by_code.get(code) if code else None
        if code and user_id is None:
            errors.append(f"pegawai {code} tidak ditemukan")

        parsed.append(
            ParsedRow(
                employee_code=code,
                user_id=user_id,
                record_date=record_date,
                raw_status=raw_status,
                clock_in=clock_in,
                clock_out=clock_out,
                overtime_hours=overtime_hours,
                reference_no=reference_no,
                notes=notes,
                is_valid=not errors,
                parse_error="; ".join(errors) if errors else None,
            )
        )
    return parsed
