"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { AssignmentEditor } from "@/components/report/assignment-editor";
import { DailyEditor } from "@/components/report/daily-editor";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiError, api, downloadApi } from "@/lib/api";
import { REPORT_STATUS_LABEL, formatDate } from "@/lib/labels";
import type { ReportDetail } from "@/lib/types";

export default function ReportEditorPage() {
  const params = useParams<{ id: string }>();
  const [report, setReport] = useState<ReportDetail | null>(null);
  const [tab, setTab] = useState<"tugas" | "harian">("tugas");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!params.id) return;
    api<ReportDetail>(`/api/v1/reports/${params.id}`)
      .then(setReport)
      .catch((err: Error) => setError(err instanceof ApiError ? err.message : "Laporan gagal dimuat"));
  }, [params.id]);

  if (error) return <p className="text-sm text-destructive">{error}</p>;
  if (!report) return <p className="text-sm text-muted-foreground">Menyusun laporan…</p>;

  const openFlags = report.flags.filter((flag) => !flag.is_resolved).length;

  return (
    <div className="space-y-6">
      <div>
        <Link href="/dashboard" className="text-sm text-muted-foreground hover:text-foreground">
          Kembali ke dasbor
        </Link>
        <div className="mt-3 flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs uppercase tracking-[0.16em] text-muted-foreground">{report.period_name}</p>
            <h1 className="mt-1 font-serif text-4xl tracking-tight">{report.owner_name}</h1>
            <p className="mt-2 text-sm text-muted-foreground">
              {report.employee_code} · {report.job_title} · {report.division}
            </p>
            <p className="mt-1 text-sm text-muted-foreground">
              {formatDate(report.period_start)} – {formatDate(report.period_end)}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() =>
                downloadApi(`/api/v1/reports/${report.id}/pdf`, `${report.employee_code}-laporan.pdf`).catch((err: Error) =>
                  setError(err.message),
                )
              }
            >
              Unduh PDF
            </Button>
            <Badge variant={report.status === "DRAFT" ? "muted" : "default"}>{REPORT_STATUS_LABEL[report.status]}</Badge>
            <Badge variant={openFlags ? "warning" : "success"}>{openFlags ? `${openFlags} temuan terbuka` : "Tanpa temuan terbuka"}</Badge>
          </div>
        </div>
        {!report.editable && (
          <p className="mt-4 rounded-md border border-dashed px-3 py-2 text-sm text-muted-foreground">
            Isian terkunci. Ubah kembali tersedia bila laporan masih draf atau diminta revisi.
          </p>
        )}
      </div>

      <div className="flex gap-2 border-b">
        {(
          [
            ["tugas", "Informasi & jadwal penugasan"],
            ["harian", "Rincian absen & lembur"],
          ] as const
        ).map(([value, label]) => (
          <button
            key={value}
            type="button"
            className={`border-b-2 px-3 py-2 text-sm ${tab === value ? "border-primary font-medium" : "border-transparent text-muted-foreground"}`}
            onClick={() => setTab(value)}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "tugas" ? (
        <AssignmentEditor report={report} onChange={setReport} />
      ) : (
        <DailyEditor report={report} onChange={setReport} />
      )}
    </div>
  );
}
