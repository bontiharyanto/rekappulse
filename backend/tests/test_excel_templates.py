from io import BytesIO

from openpyxl import load_workbook

from app.models.enums import SourceCategory
from app.services.excel_templates import TEMPLATES, build_template_workbook


def test_each_source_exports_its_header_row():
    for category, spec in TEMPLATES.items():
        workbook = load_workbook(BytesIO(build_template_workbook(category)))
        headers = [cell.value for cell in workbook.active[1]]
        assert headers == spec["headers"]
        assert workbook.active.title == spec["sheet"]
        assert "Petunjuk" in workbook.sheetnames


def test_category_filenames_match_source_codes():
    assert set(TEMPLATES) == {
        SourceCategory.ABSENSI,
        SourceCategory.CUTI_SAKIT,
        SourceCategory.FORM_LEMBUR,
        SourceCategory.FORM_PDDN,
    }
