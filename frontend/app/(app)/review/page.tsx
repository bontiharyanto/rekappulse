"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { APPROVAL_ACTION_LABEL, REPORT_STATUS_LABEL, RULE_LABEL } from "@/lib/labels";
import type { ReportDetail, ReportSummary } from "@/lib/types";

type Member = {
  report_id: string;
  employee_code: string;
  full_name: string;
  division: string;
  status: ReportSummary["status"];
  wfo: number;
  wfh: number;
  pddn: number;
  cuti: number;
  sakit: number;
  overtime_hours: string | number;
  open_critical: number;
  open_warning: number;
};

type ApprovalEvent = {
  id: string;
  step_level: number;
  action: keyof typeof APPROVAL_ACTION_LABEL;
  comment: string | null;
  line_item_ref: string | null;
  created_at: string;
  actor_name: string;
};

type AuditEvent = {
  id: string;
  entity_name: string;
  changed_at: string;
  actor_name: string | null;
  old_value_json: Record<string, unknown> | null;
  new_value_json: Record<string, unknown> | null;
};

function ReviewWorkbench() {
  const { user } = useAuth();
  const params = useSearchParams();
  const [members, setMembers] = useState<Member[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(params.get("report"));
  const [report, setReport] = useState<ReportDetail | null>(null);
  const [approvals, setApprovals] = useState<ApprovalEvent[]>([]);
  const [audits, setAudits] = useState<AuditEvent[]>([]);
  const [comment, setComment] = useState("");
  const [lineItem, setLineItem] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!user) return;
    api<{ members: Member[] }>("/api/v1/reports/team-summary")
      .then((summary) => {
        setMembers(summary.members);
        setSelectedId((current) => current ?? summary.members.find((item) => item.status === "SUBMITTED")?.report_id ?? summary.members[0]?.report_id ?? null);
      })
      .catch((err: Error) => setError(err instanceof ApiError ? err.message : "Antrian gagal dimuat"));
  }, [user]);

  useEffect(() => {
    if (!selectedId) return;
    setReport(null);
    Promise.all([
      api<ReportDetail>(`/api/v1/reports/${selectedId}`),
      api<ApprovalEvent[]>(`/api/v1/reports/${selectedId}/approvals`),
      api<AuditEvent[]>(`/api/v1/reports/${selectedId}/audit`),
    ])
      .then(([detail, history, trail]) => {
        setReport(detail);
        setApprovals(history);
        setAudits(trail);
      })
      .catch((err: Error) => setError(err instanceof ApiError ? err.message : "Laporan gagal dimuat"));
  }, [selectedId]);

  const member = members.find((item) => item.report_id === selectedId);
  const canL1 = !!user && (user.role === "REVIEWER_L1" || user.role === "ADMIN") && report?.status === "SUBMITTED";
  const canFinal = !!user && (user.role === "PROJECT_MANAGER" || user.role === "ADMIN") && report?.status === "REVIEWED_L1";

  async function decide(action: "APPROVE_L1" | "APPROVE_FINAL" | "REQUEST_REVISION") {
    if (!selectedId) return;
    setBusy(true);
    setError(null);
    try {
      await api(`/api/v1/reports/${selectedId}/decision`, {
        method: "POST",
        body: JSON.stringify({ action, comment, line_item_ref: lineItem || null }),
      });
      const [summary, detail, history, trail] = await Promise.all([
        api<{ members: Member[] }>("/api/v1/reports/team-summary"),
        api<ReportDetail>(`/api/v1/reports/${selectedId}`),
        api<ApprovalEvent[]>(`/api/v1/reports/${selectedId}/approvals`),
        api<AuditEvent[]>(`/api/v1/reports/${selectedId}/audit`),
      ]);
      setMembers(summary.members);
      setReport(detail);
      setApprovals(history);
      setAudits(trail);
      setComment("");
      setLineItem("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Keputusan gagal disimpan");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-serif text-4xl tracking-tight">Meja persetujuan</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Reviewer menutup level 1. Project manager memberi persetujuan akhir. Revisi mengembalikan laporan ke pemilik.
        </p>
      </div>
      {error && <p className="text-sm text-destructive">{error}</p>}
      <div className="grid items-start gap-4 lg:grid-cols-[240px_1fr]">
        <aside className="rounded-lg border bg-card">
          {members.map((item) => (
            <button
              key={item.report_id}
              type="button"
              className={`block w-full border-b px-3 py-3 text-left last:border-0 ${item.report_id === selectedId ? "bg-muted" : ""}`}
              onClick={() => setSelectedId(item.report_id)}
            >
              <p className="text-sm font-medium">{item.full_name}</p>
              <p className="text-xs text-muted-foreground">
                {REPORT_STATUS_LABEL[item.status]} · {item.open_critical} kritis
              </p>
            </button>
          ))}
        </aside>
        {report && member && (
          <div className="grid items-start gap-4 xl:grid-cols-2">
            <section className="space-y-4 rounded-lg border bg-card p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-serif text-2xl">{report.owner_name}</h2>
                  <p className="text-sm text-muted-foreground">
                    {report.employee_code} · {report.division}
                  </p>
                </div>
                <Badge variant={report.status === "APPROVED" ? "success" : "default"}>{REPORT_STATUS_LABEL[report.status]}</Badge>
              </div>
              <dl className="grid grid-cols-3 gap-2 text-sm">
                {(
                  [
                    ["WFO", member.wfo],
                    ["WFH", member.wfh],
                    ["PDDN", member.pddn],
                    ["Cuti", member.cuti],
                    ["Sakit", member.sakit],
                    ["Lembur", member.overtime_hours],
                  ] as const
                ).map(([label, value]) => (
                  <div key={label} className="rounded-md bg-muted px-3 py-2">
                    <dt className="text-xs text-muted-foreground">{label}</dt>
                    <dd className="font-medium">{value}</dd>
                  </div>
                ))}
              </dl>
              <div className="space-y-2">
                {report.flags.filter((flag) => !flag.is_resolved).length === 0 && (
                  <p className="text-sm text-muted-foreground">Tidak ada temuan terbuka.</p>
                )}
                {report.flags
                  .filter((flag) => !flag.is_resolved)
                  .map((flag) => (
                    <article key={flag.id} className="rounded-md border px-3 py-2 text-sm">
                      <p className={flag.severity === "CRITICAL" ? "font-medium text-destructive" : "font-medium text-amber-950"}>
                        {RULE_LABEL[flag.rule_code] ?? flag.rule_code}
                      </p>
                      <p className="mt-1">{flag.message}</p>
                      {flag.personnel_clarification && (
                        <p className="mt-2 text-muted-foreground">Klarifikasi: {flag.personnel_clarification}</p>
                      )}
                    </article>
                  ))}
              </div>
              <Link href={`/reports/${report.id}`} className="inline-block text-sm font-medium text-primary hover:underline">
                Buka editor laporan
              </Link>
            </section>
            <section className="space-y-4 rounded-lg border bg-card p-4">
              <h2 className="font-serif text-2xl">Keputusan</h2>
              {(canL1 || canFinal) && (
                <div className="space-y-2">
                  <textarea
                    className="min-h-24 w-full rounded-md border bg-card px-3 py-2 text-sm"
                    placeholder="Komentar. Wajib bila meminta revisi."
                    value={comment}
                    onChange={(event) => setComment(event.target.value)}
                  />
                  <input
                    className="h-10 w-full rounded-md border bg-card px-3 text-sm"
                    placeholder="Referensi baris, opsional"
                    value={lineItem}
                    onChange={(event) => setLineItem(event.target.value)}
                  />
                  <div className="flex flex-wrap gap-2">
                    {canL1 && (
                      <Button disabled={busy || member.open_critical > 0} onClick={() => decide("APPROVE_L1")}>
                        Setujui level 1
                      </Button>
                    )}
                    {canFinal && (
                      <Button disabled={busy || member.open_critical > 0} onClick={() => decide("APPROVE_FINAL")}>
                        Setujui akhir
                      </Button>
                    )}
                    <Button variant="outline" disabled={busy || !comment.trim()} onClick={() => decide("REQUEST_REVISION")}>
                      Minta revisi
                    </Button>
                  </div>
                </div>
              )}
              {!canL1 && !canFinal && (
                <p className="text-sm text-muted-foreground">Laporan ini tidak menunggu tindakan dari peran Anda.</p>
              )}
              <div>
                <h3 className="text-sm font-medium">Riwayat persetujuan</h3>
                <ul className="mt-2 space-y-2 text-sm">
                  {approvals.length === 0 && <li className="text-muted-foreground">Belum ada.</li>}
                  {approvals.map((event) => (
                    <li key={event.id}>
                      <span className="font-medium">{APPROVAL_ACTION_LABEL[event.action]}</span> · {event.actor_name}
                      {event.comment ? ` — ${event.comment}` : ""}
                      {event.line_item_ref ? ` (${event.line_item_ref})` : ""}
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <h3 className="text-sm font-medium">Jejak audit</h3>
                <ul className="mt-2 space-y-2 text-sm">
                  {audits.length === 0 && <li className="text-muted-foreground">Belum ada perubahan tercatat.</li>}
                  {audits.slice(0, 8).map((event) => (
                    <li key={event.id}>
                      <span className="font-medium">{event.entity_name}</span>
                      {event.actor_name ? ` · ${event.actor_name}` : ""}
                      {event.new_value_json?.status ? ` · ${String(event.new_value_json.status)}` : ""}
                    </li>
                  ))}
                </ul>
              </div>
            </section>
          </div>
        )}
      </div>
    </div>
  );
}

export default function ReviewPage() {
  return (
    <Suspense fallback={<p className="text-sm text-muted-foreground">Menyusun meja persetujuan…</p>}>
      <ReviewWorkbench />
    </Suspense>
  );
}
