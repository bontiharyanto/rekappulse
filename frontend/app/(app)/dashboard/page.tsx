"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { REPORT_STATUS_LABEL, RULE_LABEL, formatDate, isAdmin } from "@/lib/labels";
import type { ReportSummary } from "@/lib/types";

type DashFlag = {
  id: string;
  rule_code: string;
  severity: "WARNING" | "CRITICAL";
  message: string;
};

type DashReport = {
  id: string;
  user_id: string;
  owner_name: string;
  employee_code: string;
  division: string;
  period_name: string;
  status: ReportSummary["status"];
  critical_count: number;
  warning_count: number;
  flags: DashFlag[];
};

type Overview = {
  period_name: string | null;
  period_start: string | null;
  period_end: string | null;
  holidays: string[];
  draft_count: number;
  waiting_count: number;
  critical_count: number;
  warning_count: number;
  reports: DashReport[];
};

export default function DashboardPage() {
  const { user } = useAuth();
  const [overview, setOverview] = useState<Overview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  async function load() {
    const next = await api<Overview>("/api/v1/reports/overview");
    setOverview(next);
  }

  useEffect(() => {
    if (!user) return;
    load().catch((err: Error) => setError(err.message));
  }, [user]);

  async function reconcile(reportId: string) {
    setBusyId(reportId);
    setError(null);
    try {
      await api(`/api/v1/reports/${reportId}/reconcile`, { method: "POST" });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Gagal merekonsiliasi");
    } finally {
      setBusyId(null);
    }
  }

  async function submit(reportId: string) {
    setBusyId(reportId);
    setError(null);
    try {
      await api(`/api/v1/reports/${reportId}/submit`, { method: "POST" });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Pengajuan ditolak");
      await load().catch(() => undefined);
    } finally {
      setBusyId(null);
    }
  }

  const stats = [
    ["Belum selesai", overview?.draft_count ?? 0],
    ["Menunggu review", overview?.waiting_count ?? 0],
    ["Kritis", overview?.critical_count ?? 0],
    ["Peringatan", overview?.warning_count ?? 0],
  ];

  return (
    <div className="space-y-6">
      <section className="overflow-hidden rounded-lg bg-sidebar text-sidebar-foreground">
        <div className="grid gap-8 px-6 py-7 md:grid-cols-[1.3fr_0.9fr] md:px-8">
          <div>
            <p className="text-xs uppercase tracking-[0.2em] text-sidebar-foreground/55">Periode berjalan</p>
            <h1 className="mt-3 max-w-xl font-serif text-4xl leading-tight tracking-tight">
              {overview?.period_name ?? "Belum ada periode terbuka"}
            </h1>
            {overview?.period_start && overview.period_end && (
              <p className="mt-4 text-sm text-sidebar-foreground/75">
                {formatDate(overview.period_start)} – {formatDate(overview.period_end)}
                {overview.holidays.length > 0 ? ` · Libur ${overview.holidays.map((day) => formatDate(day)).join(", ")}` : ""}
              </p>
            )}
            <p className="mt-4 max-w-lg text-sm leading-6 text-sidebar-foreground/70">
              {user?.role === "PERSONNEL"
                ? "Ajukan laporan bila bobot penugasan 100 dan tidak ada temuan kritis."
                : "Buka laporan untuk melihat penugasan, jadwal M1–M4, dan absensi harian beserta temuannya."}
            </p>
          </div>
          <dl className="grid grid-cols-2 gap-px self-end overflow-hidden rounded-md bg-white/10">
            {stats.map(([label, value]) => (
              <div key={String(label)} className="bg-sidebar px-4 py-3">
                <dt className="text-xs text-sidebar-foreground/60">{label}</dt>
                <dd className="mt-1 font-serif text-3xl">{value}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      {error && <p className="text-sm text-destructive">{error}</p>}

      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="font-serif text-2xl tracking-tight">Antrian laporan</h2>
          <p className="text-sm text-muted-foreground">
            {user?.role === "PERSONNEL" ? "Hanya laporan akun Anda." : "Seluruh personel pada periode ini."}
          </p>
        </div>
        {user && isAdmin(user.role) && (
          <Link href="/import" className="text-sm font-medium text-primary hover:underline">
            Buka impor Excel
          </Link>
        )}
      </div>

      {!overview && !error && <p className="text-sm text-muted-foreground">Menyusun dasbor…</p>}

      {overview && overview.reports.length === 0 && (
        <p className="rounded-lg border border-dashed px-4 py-8 text-sm text-muted-foreground">
          Belum ada laporan pada periode ini.
        </p>
      )}

      <div className="space-y-3">
        {overview?.reports.map((report) => {
          const clean = report.critical_count === 0 && report.warning_count === 0;
          const editable = report.status === "DRAFT" || report.status === "NEED_REVISION";
          const maySubmit = editable && user && (isAdmin(user.role) || user.id === report.user_id);
          const grouped = report.flags.reduce<Record<string, number>>((bag, flag) => {
            bag[flag.rule_code] = (bag[flag.rule_code] ?? 0) + 1;
            return bag;
          }, {});
          return (
            <article key={report.id} className="rounded-lg border bg-card">
              <div className="flex flex-wrap items-start justify-between gap-4 px-4 py-4">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-medium">{report.owner_name}</h3>
                    <Badge variant={clean ? "success" : report.critical_count > 0 ? "danger" : "warning"}>
                      {clean ? "Siap" : report.critical_count > 0 ? "Ada temuan kritis" : "Ada peringatan"}
                    </Badge>
                    <Badge variant={report.status === "DRAFT" ? "muted" : "default"}>{REPORT_STATUS_LABEL[report.status]}</Badge>
                  </div>
                  <p className="mt-1 text-sm text-muted-foreground">
                    {report.employee_code} · {report.division}
                  </p>
                  {!clean && (
                    <p className="mt-2 text-sm">
                      {Object.entries(grouped)
                        .map(([code, count]) => `${count} ${RULE_LABEL[code] ?? code}`)
                        .join(" · ")}
                    </p>
                  )}
                </div>
                <div className="flex gap-2">
                  <Link href={`/reports/${report.id}`} className="inline-flex h-8 items-center rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground">
                    Buka laporan
                  </Link>
                  <Button variant="outline" size="sm" disabled={busyId === report.id} onClick={() => reconcile(report.id)}>
                    Periksa ulang
                  </Button>
                  {maySubmit && (
                    <Button size="sm" disabled={busyId === report.id || report.critical_count > 0} onClick={() => submit(report.id)}>
                      Ajukan
                    </Button>
                  )}
                </div>
              </div>
              {report.flags.length > 0 && (
                <ul className="space-y-1 border-t px-4 py-3 text-sm">
                  {report.flags.slice(0, 4).map((flag) => (
                    <li key={flag.id} className={flag.severity === "CRITICAL" ? "text-destructive" : "text-amber-950"}>
                      <span className="font-medium">{RULE_LABEL[flag.rule_code] ?? flag.rule_code}. </span>
                      {flag.message}
                    </li>
                  ))}
                  {report.flags.length > 4 && (
                    <li className="text-muted-foreground">{report.flags.length - 4} temuan lain tersimpan pada laporan ini.</li>
                  )}
                </ul>
              )}
            </article>
          );
        })}
      </div>
    </div>
  );
}
