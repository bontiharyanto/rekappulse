"use client";

import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { REPORT_STATUS_LABEL, formatDate, isAdmin } from "@/lib/labels";
import type { Period, ReportSummary } from "@/lib/types";

type FlagRow = {
  id: string;
  rule_code: string;
  severity: "WARNING" | "CRITICAL";
  message: string;
};

const NEXT = [
  ["Milestone 3", "Editor penugasan, jadwal M1–M4, dan log harian."],
  ["Milestone 4", "Meja persetujuan, audit, PDF, dan rekap tim."],
];

export default function DashboardPage() {
  const { user } = useAuth();
  const [periods, setPeriods] = useState<Period[]>([]);
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [flags, setFlags] = useState<Record<string, FlagRow[]>>({});

  useEffect(() => {
    if (!user) return;
    Promise.all([api<Period[]>("/api/v1/periods"), api<ReportSummary[]>("/api/v1/reports")])
      .then(([nextPeriods, nextReports]) => {
        setPeriods(nextPeriods);
        setReports(nextReports);
      })
      .catch((err: Error) => setError(err.message));
  }, [user]);

  const openPeriod = periods.find((period) => period.status === "OPEN");

  async function reconcile(reportId: string, keepError = false) {
    if (!keepError) setError(null);
    try {
      const rows = await api<FlagRow[]>(`/api/v1/reports/${reportId}/reconcile`, { method: "POST" });
      setFlags((current) => ({ ...current, [reportId]: rows }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Gagal merekonsiliasi");
    }
  }

  async function submit(reportId: string) {
    setError(null);
    try {
      const updated = await api<ReportSummary>(`/api/v1/reports/${reportId}/submit`, { method: "POST" });
      setReports((current) => current.map((item) => (item.id === reportId ? updated : item)));
      await reconcile(reportId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Pengajuan ditolak");
      await reconcile(reportId, true);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-3xl tracking-tight">Dasbor</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {user?.role === "PERSONNEL" ? "Laporan yang terikat pada akun Anda." : "Periode berjalan dan laporan di tenant ini."}
        </p>
      </div>
      {error && <p className="text-sm text-destructive">{error}</p>}
      <div className="grid gap-4 lg:grid-cols-[1.2fr_0.8fr]">
        <Card>
          <CardHeader>
            <CardDescription>Periode terbuka</CardDescription>
            <CardTitle>{openPeriod ? openPeriod.name : "Belum ada periode terbuka"}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {openPeriod ? (
              <>
                <p>
                  {formatDate(openPeriod.start_date)} – {formatDate(openPeriod.end_date)}
                </p>
                <p className="text-muted-foreground">
                  Hari libur tercatat: {openPeriod.holidays_json.length === 0 ? "tidak ada" : openPeriod.holidays_json.join(", ")}
                </p>
              </>
            ) : (
              <p className="text-muted-foreground">Admin dapat membuka periode dari menu Periode.</p>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardDescription>Cakupan akses</CardDescription>
            <CardTitle>{reports.length} laporan terlihat</CardTitle>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            Personel hanya melihat laporannya sendiri. Reviewer, project manager, dan admin melihat seluruh laporan di
            tenant ini.
          </CardContent>
        </Card>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Laporan</CardTitle>
          <CardDescription>
            Pengajuan ditolak bila bobot penugasan belum 100. Pemeriksaan lain memakai berkas Excel yang sudah dikomit.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {reports.length === 0 ? (
            <p className="text-sm text-muted-foreground">Tidak ada laporan untuk akun ini.</p>
          ) : (
            <ul className="divide-y">
              {reports.map((report) => {
                const editable = report.status === "DRAFT" || report.status === "NEED_REVISION";
                const maySubmit = editable && user && (isAdmin(user.role) || user.id === report.user_id);
                return (
                  <li key={report.id} className="space-y-2 py-3 text-sm">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <p className="font-medium">{report.owner_name}</p>
                        <p className="text-muted-foreground">{report.period_name}</p>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant={report.status === "DRAFT" ? "muted" : report.status === "APPROVED" ? "success" : "default"}>
                          {REPORT_STATUS_LABEL[report.status]}
                        </Badge>
                        <Button variant="outline" size="sm" onClick={() => reconcile(report.id)}>
                          Periksa
                        </Button>
                        {maySubmit && (
                          <Button size="sm" onClick={() => submit(report.id)}>
                            Ajukan
                          </Button>
                        )}
                      </div>
                    </div>
                    {(flags[report.id] ?? []).map((flag) => (
                      <p key={flag.id} className={flag.severity === "CRITICAL" ? "text-destructive" : "text-amber-900"}>
                        {flag.rule_code}: {flag.message}
                      </p>
                    ))}
                  </li>
                );
              })}
            </ul>
          )}
        </CardContent>
      </Card>
      <div className="grid gap-3 md:grid-cols-2">
        {NEXT.map(([title, copy]) => (
          <div key={title} className="rounded-lg border border-dashed bg-card/60 p-4">
            <p className="text-xs uppercase tracking-wide text-muted-foreground">{title}</p>
            <p className="mt-2 text-sm">{copy}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
