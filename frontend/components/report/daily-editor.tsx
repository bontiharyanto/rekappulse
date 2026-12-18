"use client";

import { useMemo, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiError, api } from "@/lib/api";
import { DAY_STATUS_LABEL, RULE_LABEL, formatDate } from "@/lib/labels";
import type { DailyLog, ReportDetail, ReportFlag } from "@/lib/types";

function clock(value: string | null) {
  return value ? value.slice(0, 5) : "";
}

function rowTone(log: DailyLog, holiday: boolean) {
  if (log.day_status === "LIBUR" || holiday) return "bg-red-50";
  if (log.day_status === "WFH" || log.day_status === "PDDN") return "bg-sky-50";
  if (log.day_status === "CUTI" || log.day_status === "SAKIT") return "bg-amber-50";
  return "bg-card";
}

export function DailyEditor({ report, onChange }: { report: ReportDetail; onChange: (next: ReportDetail) => void }) {
  const holidays = useMemo(() => new Set(report.holidays), [report.holidays]);
  const flagsByLog = useMemo(() => {
    const grouped = new Map<string, ReportFlag[]>();
    for (const flag of report.flags) {
      if (!flag.daily_log_id || flag.is_resolved) continue;
      const list = grouped.get(flag.daily_log_id) ?? [];
      list.push(flag);
      grouped.set(flag.daily_log_id, list);
    }
    return grouped;
  }, [report.flags]);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draft, setDraft] = useState<DailyLog | null>(null);
  const [flag, setFlag] = useState<ReportFlag | null>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function open(log: DailyLog) {
    setEditingId(log.id);
    setDraft({ ...log, clock_in: clock(log.clock_in), clock_out: clock(log.clock_out), overtime_start: clock(log.overtime_start) });
    setError(null);
  }

  async function save() {
    if (!draft) return;
    setBusy(true);
    setError(null);
    try {
      const next = await api<ReportDetail>(`/api/v1/reports/${report.id}/daily-logs/${draft.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          day_status: draft.day_status,
          clock_in: draft.clock_in || null,
          clock_out: draft.clock_out || null,
          overtime_start: draft.overtime_start || null,
          overtime_hours: Number(draft.overtime_hours) || 0,
          daily_activity_notes: draft.daily_activity_notes,
        }),
      });
      onChange(next);
      setEditingId(null);
      setDraft(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Log harian gagal disimpan");
    } finally {
      setBusy(false);
    }
  }

  async function sendClarification() {
    if (!flag) return;
    setBusy(true);
    setError(null);
    try {
      const next = await api<ReportDetail>(`/api/v1/reports/${report.id}/flags/${flag.id}/clarification`, {
        method: "POST",
        body: JSON.stringify({ personnel_clarification: note }),
      });
      onChange(next);
      setFlag(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Klarifikasi gagal disimpan");
    } finally {
      setBusy(false);
    }
  }

  async function resolve(current: ReportFlag, isResolved: boolean) {
    setBusy(true);
    setError(null);
    try {
      const next = await api<ReportDetail>(`/api/v1/reports/${report.id}/flags/${current.id}/resolve`, {
        method: "POST",
        body: JSON.stringify({ is_resolved: isResolved }),
      });
      onChange(next);
      setFlag(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Status temuan gagal diubah");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3">
      <p className="text-sm text-muted-foreground">
        Biru untuk WFH dan perjalanan dinas. Merah untuk libur. Kuning untuk cuti atau sakit.
      </p>
      {error && <p className="text-sm text-destructive">{error}</p>}
      <div className="overflow-x-auto rounded-lg border">
        <table className="w-full min-w-[760px] text-sm">
          <thead className="border-b bg-card text-left text-xs text-muted-foreground">
            <tr>
              <th className="px-3 py-3 font-medium">Tanggal</th>
              <th className="px-3 py-3 font-medium">Status</th>
              <th className="px-3 py-3 font-medium">Masuk</th>
              <th className="px-3 py-3 font-medium">Pulang</th>
              <th className="px-3 py-3 font-medium">Lembur</th>
              <th className="px-3 py-3 font-medium">Catatan</th>
              <th className="px-3 py-3 font-medium" />
            </tr>
          </thead>
          <tbody>
            {report.daily_logs.map((log) => {
              const holiday = holidays.has(log.log_date);
              const flags = flagsByLog.get(log.id) ?? [];
              const openRow = editingId === log.id && draft;
              return (
                <tr key={log.id} className={`border-b align-top last:border-0 ${rowTone(log, holiday)}`}>
                  <td className="px-3 py-3">
                    <p className="font-medium">{formatDate(log.log_date)}</p>
                    {holiday && <p className="text-xs text-destructive">Libur resmi</p>}
                    {flags.length > 0 && (
                      <div className="mt-2 space-y-1">
                        {flags.map((item) => (
                          <button
                            key={item.id}
                            type="button"
                            className="block text-left text-xs underline"
                            onClick={() => {
                              setFlag(item);
                              setNote(item.personnel_clarification ?? "");
                              setError(null);
                            }}
                          >
                            <Badge variant={item.severity === "CRITICAL" ? "danger" : "warning"}>
                              {RULE_LABEL[item.rule_code] ?? item.rule_code}
                            </Badge>
                          </button>
                        ))}
                      </div>
                    )}
                  </td>
                  {openRow ? (
                    <>
                      <td className="px-3 py-3">
                        <select
                          className="h-8 rounded-md border bg-card px-2"
                          value={draft.day_status}
                          onChange={(event) => setDraft({ ...draft, day_status: event.target.value as DailyLog["day_status"] })}
                        >
                          {Object.entries(DAY_STATUS_LABEL).map(([value, label]) => (
                            <option key={value} value={value}>
                              {label}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="px-3 py-3">
                        <Input className="h-8 w-28" type="time" value={draft.clock_in ?? ""} onChange={(event) => setDraft({ ...draft, clock_in: event.target.value })} />
                      </td>
                      <td className="px-3 py-3">
                        <Input className="h-8 w-28" type="time" value={draft.clock_out ?? ""} onChange={(event) => setDraft({ ...draft, clock_out: event.target.value })} />
                      </td>
                      <td className="px-3 py-3">
                        <Input
                          className="h-8 w-20"
                          type="number"
                          min={0}
                          step="0.5"
                          value={draft.overtime_hours}
                          onChange={(event) => setDraft({ ...draft, overtime_hours: event.target.value })}
                        />
                      </td>
                      <td className="px-3 py-3">
                        <textarea
                          className="min-h-16 w-full rounded-md border bg-card px-2 py-1 text-xs"
                          value={draft.daily_activity_notes}
                          onChange={(event) => setDraft({ ...draft, daily_activity_notes: event.target.value })}
                        />
                        <div className="mt-2 flex gap-2">
                          <Button size="sm" disabled={busy} onClick={save}>
                            Simpan
                          </Button>
                          <Button size="sm" variant="outline" onClick={() => setEditingId(null)}>
                            Batal
                          </Button>
                        </div>
                      </td>
                      <td />
                    </>
                  ) : (
                    <>
                      <td className="px-3 py-3">{DAY_STATUS_LABEL[log.day_status]}</td>
                      <td className="px-3 py-3">{clock(log.clock_in) || "—"}</td>
                      <td className="px-3 py-3">{clock(log.clock_out) || "—"}</td>
                      <td className="px-3 py-3">{Number(log.overtime_hours) > 0 ? `${log.overtime_hours} jam` : "—"}</td>
                      <td className="px-3 py-3 text-muted-foreground">{log.daily_activity_notes || "—"}</td>
                      <td className="px-3 py-3 text-right">
                        {report.editable && (
                          <Button size="sm" variant="outline" onClick={() => open(log)}>
                            Ubah
                          </Button>
                        )}
                      </td>
                    </>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {flag && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4">
          <div className="w-full max-w-lg rounded-lg bg-card p-5 shadow-xl">
            <p className="text-xs uppercase tracking-[0.16em] text-muted-foreground">{RULE_LABEL[flag.rule_code] ?? flag.rule_code}</p>
            <h3 className="mt-2 font-serif text-2xl">Klarifikasi temuan</h3>
            <p className="mt-3 text-sm">{flag.message}</p>
            <textarea
              className="mt-4 min-h-28 w-full rounded-md border bg-card px-3 py-2 text-sm"
              value={note}
              disabled={!report.can_clarify || busy}
              onChange={(event) => setNote(event.target.value)}
              placeholder="Jelaskan selisih ini"
            />
            {flag.personnel_clarification && (
              <p className="mt-2 text-xs text-muted-foreground">Klarifikasi tersimpan. Reviewer dapat menutup temuan setelah membaca penjelasan ini.</p>
            )}
            <div className="mt-4 flex flex-wrap justify-end gap-2">
              <Button variant="outline" onClick={() => setFlag(null)}>
                Tutup
              </Button>
              {report.can_clarify && (
                <Button disabled={busy || !note.trim()} onClick={sendClarification}>
                  Simpan klarifikasi
                </Button>
              )}
              {report.can_resolve && (
                <Button variant="secondary" disabled={busy || !flag.personnel_clarification} onClick={() => resolve(flag, !flag.is_resolved)}>
                  {flag.is_resolved ? "Buka kembali" : "Tandai selesai"}
                </Button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
