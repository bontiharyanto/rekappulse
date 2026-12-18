"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiError, api, downloadApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { REPORT_STATUS_LABEL, formatDate } from "@/lib/labels";
import type { ReportSummary } from "@/lib/types";

type Member = {
  report_id: string;
  employee_code: string;
  full_name: string;
  division: string;
  job_title: string;
  status: ReportSummary["status"];
  wfo: number;
  wfh: number;
  pddn: number;
  cuti: number;
  sakit: number;
  libur: number;
  overtime_hours: string | number;
  open_critical: number;
  open_warning: number;
};

type TeamSummary = {
  period_name: string;
  period_start: string;
  period_end: string;
  members: Member[];
};

export default function TeamPage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState<TeamSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!user) return;
    api<TeamSummary>("/api/v1/reports/team-summary")
      .then(setSummary)
      .catch((err: Error) => setError(err instanceof ApiError ? err.message : "Rekap tim gagal dimuat"));
  }, [user]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-muted-foreground">Periode berjalan</p>
          <h1 className="mt-1 font-serif text-4xl tracking-tight">{summary?.period_name ?? "Rekap tim"}</h1>
          {summary && (
            <p className="mt-2 text-sm text-muted-foreground">
              {formatDate(summary.period_start)} – {formatDate(summary.period_end)}
            </p>
          )}
        </div>
        {user && user.role !== "PERSONNEL" && (
          <Button
            variant="outline"
            onClick={() => downloadApi("/api/v1/reports/export/team", "rekap-tim.xlsx").catch((err: Error) => setError(err.message))}
          >
            Unduh Excel tim
          </Button>
        )}
      </div>
      {error && <p className="text-sm text-destructive">{error}</p>}
      {!summary && !error && <p className="text-sm text-muted-foreground">Menyusun rekap…</p>}
      {summary && (
        <div className="overflow-x-auto rounded-lg border bg-card">
          <table className="w-full min-w-[860px] text-sm">
            <thead className="border-b text-left text-xs text-muted-foreground">
              <tr>
                {["Personel", "Status", "WFO", "WFH", "PDDN", "Cuti", "Sakit", "Libur", "Lembur", "Temuan", ""].map((label) => (
                  <th key={label || "aksi"} className="px-3 py-3 font-medium">
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {summary.members.map((member) => (
                <tr key={member.report_id} className="border-b last:border-0">
                  <td className="px-3 py-3">
                    <p className="font-medium">{member.full_name}</p>
                    <p className="text-xs text-muted-foreground">
                      {member.employee_code} · {member.division}
                    </p>
                  </td>
                  <td className="px-3 py-3">
                    <Badge variant={member.status === "DRAFT" ? "muted" : "default"}>{REPORT_STATUS_LABEL[member.status]}</Badge>
                  </td>
                  <td className="px-3 py-3">{member.wfo}</td>
                  <td className="px-3 py-3">{member.wfh}</td>
                  <td className="px-3 py-3">{member.pddn}</td>
                  <td className="px-3 py-3">{member.cuti}</td>
                  <td className="px-3 py-3">{member.sakit}</td>
                  <td className="px-3 py-3">{member.libur}</td>
                  <td className="px-3 py-3">{member.overtime_hours}</td>
                  <td className="px-3 py-3">
                    {member.open_critical + member.open_warning === 0
                      ? "—"
                      : `${member.open_critical} kritis · ${member.open_warning} peringatan`}
                  </td>
                  <td className="px-3 py-3 text-right">
                    <Link href={`/review?report=${member.report_id}`} className="text-sm font-medium text-primary hover:underline">
                      Tinjau
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
