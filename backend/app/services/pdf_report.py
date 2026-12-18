"""Formal monthly personnel report rendered from HTML."""

from __future__ import annotations

import os
from html import escape

from app.services.team_summary import MemberSnapshot

_STATUS_LABEL = {
    "DRAFT": "Draf",
    "SUBMITTED": "Diajukan",
    "NEED_REVISION": "Perlu revisi",
    "REVIEWED_L1": "Direview level 1",
    "APPROVED": "Disetujui",
}

_ACTION_LABEL = {
    "SUBMIT": "Diajukan",
    "REQUEST_REVISION": "Minta revisi",
    "APPROVE_L1": "Persetujuan level 1",
    "APPROVE_FINAL": "Persetujuan akhir",
}


def _text(value) -> str:
    return escape("" if value is None else str(value))


def render_report_html(
    member: MemberSnapshot,
    period_name: str,
    period_range: str,
    approvals: list[dict],
    reviewer_name: str,
    manager_name: str,
) -> str:
    counts = member.counts
    assignment_rows = "".join(
        "<tr>"
        f"<td>{_text(row.task_name)}</td>"
        f"<td>{_text(row.task_type.value if hasattr(row.task_type, 'value') else row.task_type)}</td>"
        f"<td>{_text(row.status_code.value if hasattr(row.status_code, 'value') else row.status_code)}</td>"
        f"<td class='num'>{_text(row.weight_pct)}</td>"
        "</tr>"
        for row in member.assignments
    ) or "<tr><td colspan='4'>Tidak ada penugasan.</td></tr>"
    day_rows = "".join(
        "<tr>"
        f"<td>{_text(row.log_date)}</td>"
        f"<td>{_text(row.day_status.value if hasattr(row.day_status, 'value') else row.day_status)}</td>"
        f"<td>{_text(row.clock_in or '—')}</td>"
        f"<td>{_text(row.clock_out or '—')}</td>"
        f"<td class='num'>{_text(row.overtime_hours)}</td>"
        f"<td>{_text(row.daily_activity_notes)}</td>"
        "</tr>"
        for row in member.days
    ) or "<tr><td colspan='6'>Tidak ada log harian.</td></tr>"
    history = "".join(
        f"<li><strong>{_text(_ACTION_LABEL.get(item['action'], item['action']))}</strong> · {_text(item['actor_name'])}"
        f"{'' if not item.get('comment') else ' — ' + _text(item['comment'])}</li>"
        for item in approvals
    ) or "<li>Belum ada riwayat persetujuan.</li>"
    status = member.status.value if hasattr(member.status, "value") else str(member.status)
    return f"""<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8" />
  <title>Laporan {_text(member.full_name)}</title>
  <style>
    @page {{ size: A4; margin: 16mm 14mm 18mm; }}
    body {{ font-family: "Source Serif 4", "Liberation Serif", serif; color: #1a2421; font-size: 11px; }}
    h1 {{ font-size: 22px; margin: 0; }}
    h2 {{ font-size: 14px; margin: 18px 0 6px; }}
    .kicker {{ letter-spacing: 0.16em; text-transform: uppercase; font-size: 10px; color: #6b5a4e; }}
    .rule {{ height: 3px; background: #1a2421; margin: 10px 0 14px; }}
    .meta {{ width: 100%; margin-bottom: 8px; }}
    .meta td {{ vertical-align: top; padding: 2px 8px 2px 0; }}
    table.data {{ width: 100%; border-collapse: collapse; }}
    table.data th, table.data td {{ border-bottom: 1px solid #d9d0c7; padding: 4px 6px; text-align: left; }}
    table.data th {{ background: #1a2421; color: #f6f1ea; font-weight: 600; }}
    .num {{ text-align: right; }}
    .stats td {{ padding: 6px 10px; background: #f6f1ea; }}
    .sign {{ width: 100%; margin-top: 28px; }}
    .sign td {{ width: 33%; text-align: center; vertical-align: top; padding-top: 8px; }}
    .line {{ margin-top: 48px; border-top: 1px solid #1a2421; padding-top: 4px; }}
    ul {{ margin: 4px 0 0; padding-left: 16px; }}
  </style>
</head>
<body>
  <p class="kicker">RekapPulse · Laporan personel bulanan</p>
  <h1>{_text(member.full_name)}</h1>
  <div class="rule"></div>
  <table class="meta">
    <tr><td>NIK / kode</td><td>{_text(member.employee_code)}</td><td>Periode</td><td>{_text(period_name)}</td></tr>
    <tr><td>Jabatan</td><td>{_text(member.job_title)}</td><td>Rentang</td><td>{_text(period_range)}</td></tr>
    <tr><td>Divisi</td><td>{_text(member.division)}</td><td>Status</td><td>{_text(_STATUS_LABEL.get(status, status))}</td></tr>
  </table>
  <h2>Ikhtisar kehadiran</h2>
  <table class="stats">
    <tr>
      <td>WFO<br/><strong>{counts.get("WFO", 0)}</strong></td>
      <td>WFH<br/><strong>{counts.get("WFH", 0)}</strong></td>
      <td>PDDN<br/><strong>{counts.get("PDDN", 0)}</strong></td>
      <td>Cuti<br/><strong>{counts.get("CUTI", 0)}</strong></td>
      <td>Sakit<br/><strong>{counts.get("SAKIT", 0)}</strong></td>
      <td>Libur<br/><strong>{counts.get("LIBUR", 0)}</strong></td>
      <td>Lembur (jam)<br/><strong>{_text(member.overtime_hours)}</strong></td>
    </tr>
  </table>
  <h2>Penugasan</h2>
  <table class="data">
    <thead><tr><th>Tugas</th><th>Jenis</th><th>Status</th><th>Bobot</th></tr></thead>
    <tbody>{assignment_rows}</tbody>
  </table>
  <h2>Rincian harian</h2>
  <table class="data">
    <thead><tr><th>Tanggal</th><th>Status</th><th>Masuk</th><th>Pulang</th><th>Lembur</th><th>Catatan</th></tr></thead>
    <tbody>{day_rows}</tbody>
  </table>
  <h2>Riwayat persetujuan</h2>
  <ul>{history}</ul>
  <h2>Tanda tangan</h2>
  <table class="sign">
    <tr>
      <td>Personel<div class="line">{_text(member.full_name)}</div></td>
      <td>Reviewer level 1<div class="line">{_text(reviewer_name)}</div></td>
      <td>Project manager<div class="line">{_text(manager_name)}</div></td>
    </tr>
  </table>
</body>
</html>"""


def render_pdf(html: str) -> bytes:
    brew = "/opt/homebrew/lib"
    if os.path.isdir(brew):
        current = os.environ.get("DYLD_FALLBACK_LIBRARY_PATH", "")
        if brew not in current.split(":"):
            os.environ["DYLD_FALLBACK_LIBRARY_PATH"] = f"{brew}:{current}" if current else brew
    try:
        from weasyprint import HTML
    except OSError as exc:
        raise RuntimeError("Pustaka WeasyPrint belum tersedia di mesin ini") from exc
    return HTML(string=html).write_pdf()
