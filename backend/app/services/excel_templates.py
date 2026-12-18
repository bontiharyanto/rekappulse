"""Blank Excel workbooks whose headers match the import column mapper."""

from __future__ import annotations

from datetime import date, time
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from app.models.enums import SourceCategory

HEADER_FILL = PatternFill("solid", fgColor="1A2421")
HEADER_FONT = Font(name="Calibri", bold=True, color="F4F1EA")
EXAMPLE_FILL = PatternFill("solid", fgColor="F4EFE4")
BODY_FONT = Font(name="Calibri", size=11)
THIN = Border(
    left=Side(style="thin", color="D9D2C5"),
    right=Side(style="thin", color="D9D2C5"),
    top=Side(style="thin", color="D9D2C5"),
    bottom=Side(style="thin", color="D9D2C5"),
)

TEMPLATES = {
    SourceCategory.ABSENSI: {
        "sheet": "Absensi",
        "headers": ["Kode", "Tanggal", "Status", "Masuk", "Pulang"],
        "kinds": ["text", "date", "text", "time", "time"],
        "widths": [16, 16, 14, 12, 12],
        "rows": [
            ["EMP001", date(2026, 9, 10), "WFH", time(8, 0), time(17, 0)],
            ["EMP002", date(2026, 9, 11), "WFO", time(8, 20), time(17, 0)],
            ["EMP001", date(2026, 9, 12), "LIBUR", None, None],
        ],
        "list": ("C", '"WFO,WFH,PDDN,CUTI,SAKIT,LIBUR"'),
        "notes": [
            "Baris 1 adalah header. Baris contoh memakai EMP001 dan EMP002; hapus atau ganti sebelum komit.",
            "Status: WFO, WFH, PDDN, CUTI, SAKIT, atau LIBUR. Hadir dibaca sebagai WFO, Dinas sebagai PDDN.",
            "Masuk dan Pulang boleh kosong untuk cuti, sakit, atau libur.",
            "Saat impor pilih kategori ABSENSI, baris header 1, lalu petakan Kode, Tanggal, Status, Masuk, dan Pulang.",
        ],
    },
    SourceCategory.CUTI_SAKIT: {
        "sheet": "Cuti Sakit",
        "headers": ["Kode", "Tanggal", "Status", "Nomor"],
        "kinds": ["text", "date", "text", "text"],
        "widths": [16, 16, 14, 18],
        "rows": [
            ["EMP001", date(2026, 9, 18), "CUTI", "C-0918"],
            ["EMP002", date(2026, 9, 16), "SAKIT", "S-0916"],
        ],
        "list": ("C", '"CUTI,SAKIT"'),
        "notes": [
            "Satu baris untuk satu tanggal. Jangan menggabungkan rentang tanggal dalam satu sel.",
            "Jika log harian pada tanggal yang sama berisi WFO, WFH, PDDN, atau lembur, temuan menjadi kritis.",
            "Saat impor pilih kategori CUTI_SAKIT dan petakan Kode, Tanggal, Status, serta Nomor.",
        ],
    },
    SourceCategory.FORM_LEMBUR: {
        "sheet": "Lembur",
        "headers": ["Kode", "Tanggal", "Jam", "Nomor"],
        "kinds": ["text", "date", "hours", "text"],
        "widths": [16, 16, 12, 18],
        "rows": [
            ["EMP001", date(2026, 9, 21), 2, "LB-0921"],
            ["EMP002", date(2026, 9, 17), 1, "LB-0917"],
        ],
        "list": None,
        "notes": [
            "Jam diisi angka, misalnya 2 atau 1,5, dan dicocokkan dengan jam lembur pada log harian.",
            "Kerja pada hari libur atau akhir pekan juga membutuhkan form ini bila tidak ada catatan kegiatan.",
            "Saat impor pilih kategori FORM_LEMBUR dan petakan Kode, Tanggal, Jam, serta Nomor.",
        ],
    },
    SourceCategory.FORM_PDDN: {
        "sheet": "PDDN",
        "headers": ["Kode", "Tanggal", "Nomor", "Tujuan"],
        "kinds": ["text", "date", "text", "text"],
        "widths": [16, 16, 18, 32],
        "rows": [
            ["EMP001", date(2026, 9, 16), "PD-0916", "Kantor wilayah"],
            ["EMP002", date(2026, 9, 18), "PD-0918", "Kantor wilayah"],
        ],
        "list": None,
        "notes": [
            "Setiap tanggal perjalanan dinas menjadi satu baris.",
            "Jika form ini ada, status harian pada tanggal yang sama harus PDDN.",
            "Saat impor pilih kategori FORM_PDDN dan petakan Kode, Tanggal, Nomor, serta Tujuan.",
        ],
    },
}


def build_template_workbook(source_category: SourceCategory) -> bytes:
    spec = TEMPLATES[source_category]
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = spec["sheet"]
    headers = spec["headers"]
    for column, name in enumerate(headers, start=1):
        cell = sheet.cell(1, column, name)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(vertical="center")
        cell.border = THIN
    sheet.row_dimensions[1].height = 22
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"
    sheet["A1"].comment = Comment("Jangan mengubah nama kolom pada baris header.", "RekapPulse")

    for row_index, row in enumerate(spec["rows"], start=2):
        for column, value in enumerate(row, start=1):
            cell = sheet.cell(row_index, column, value)
            cell.font = BODY_FONT
            cell.fill = EXAMPLE_FILL
            cell.border = THIN
            kind = spec["kinds"][column - 1]
            if kind == "date":
                cell.number_format = "YYYY-MM-DD"
            elif kind == "time":
                cell.number_format = "HH:MM"
            elif kind == "hours":
                cell.number_format = "0.00"
    for index, width in enumerate(spec["widths"], start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    if spec["list"] is not None:
        column, formula = spec["list"]
        validation = DataValidation(type="list", formula1=formula, allow_blank=True)
        validation.add(f"{column}2:{column}200")
        sheet.add_data_validation(validation)

    notes = workbook.create_sheet("Petunjuk")
    notes["A1"] = f"Template {source_category.value}"
    notes["A1"].font = Font(name="Calibri", bold=True, size=16, color="1A2421")
    for index, line in enumerate(spec["notes"], start=3):
        notes.cell(index, 1, line).alignment = Alignment(wrap_text=True, vertical="top")
        notes.row_dimensions[index].height = 32
    notes.column_dimensions["A"].width = 96

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
