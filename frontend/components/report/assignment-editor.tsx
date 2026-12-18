"use client";

import { useEffect, useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiError, api } from "@/lib/api";
import { ASSIGNMENT_STATUS_LABEL, PHASE_LABEL, PHASES, RULE_LABEL, TASK_TYPE_LABEL } from "@/lib/labels";
import type { Assignment, Phase, ReportDetail, ReportFlag, ScheduleMatrix } from "@/lib/types";

type DraftAssignment = Assignment & { membersInput: string };

const OFFSETS = ["-1", "0", "1"] as const;
const WEEKS = ["M1", "M2", "M3", "M4"] as const;
const MONTH_LABEL = { "-1": "Bulan −1", "0": "Bulan ini", "1": "Bulan +1" } as const;

const PHASE_CLASS: Record<Phase, string> = {
  empty: "bg-muted text-muted-foreground",
  plan: "bg-amber-200 text-amber-950",
  progress: "bg-sky-200 text-sky-950",
  done: "bg-emerald-200 text-emerald-950",
  issue: "bg-rose-200 text-rose-950",
};

function blankSchedule(): ScheduleMatrix {
  const week = { M1: "empty" as const, M2: "empty" as const, M3: "empty" as const, M4: "empty" as const };
  return { "-1": { ...week }, "0": { ...week }, "1": { ...week } };
}

function asNumber(value: string | number) {
  const parsed = typeof value === "number" ? value : Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function withMembers(row: Assignment): DraftAssignment {
  return { ...row, membersInput: (row.team_members_json.M ?? []).join(", ") };
}

function nextPhase(phase: Phase): Phase {
  const index = PHASES.indexOf(phase);
  return PHASES[(index + 1) % PHASES.length];
}

export function AssignmentEditor({
  report,
  onChange,
}: {
  report: ReportDetail;
  onChange: (next: ReportDetail) => void;
}) {
  const [rows, setRows] = useState<DraftAssignment[]>(() => report.assignments.map(withMembers));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setRows(report.assignments.map(withMembers));
  }, [report]);

  const total = useMemo(() => rows.reduce((sum, row) => sum + asNumber(row.weight_pct), 0), [rows]);
  const weightOk = Math.abs(total - 100) < 0.001;
  const weightFlags = report.flags.filter((flag) => flag.rule_code === "WEIGHT_SUM_INVALID" && !flag.is_resolved);

  function update(id: string, patch: Partial<DraftAssignment>) {
    setRows((current) => current.map((row) => (row.id === id ? { ...row, ...patch } : row)));
  }

  function cycle(id: string, offset: (typeof OFFSETS)[number], week: (typeof WEEKS)[number]) {
    if (!report.editable) return;
    setRows((current) =>
      current.map((row) => {
        if (row.id !== id) return row;
        const schedule = {
          "-1": { ...row.schedule_matrix_json["-1"] },
          "0": { ...row.schedule_matrix_json["0"] },
          "1": { ...row.schedule_matrix_json["1"] },
        };
        schedule[offset][week] = nextPhase(schedule[offset][week] ?? "empty");
        return { ...row, schedule_matrix_json: schedule };
      }),
    );
  }

  async function save() {
    setBusy(true);
    setError(null);
    try {
      const next = await api<ReportDetail>(`/api/v1/reports/${report.id}/assignments`, {
        method: "PUT",
        body: JSON.stringify({
          assignments: rows.map((row) => ({
            id: row.id.startsWith("new-") ? null : row.id,
            task_name: row.task_name,
            task_type: row.task_type,
            status_code: row.status_code,
            weight_pct: asNumber(row.weight_pct),
            activity_log: row.activity_log,
            issue_resolution: row.issue_resolution,
            pending_issue_plan: row.pending_issue_plan,
            team_members_json: {
              DD: row.team_members_json.DD,
              AD: row.team_members_json.AD,
              M: row.membersInput.split(",").map((name) => name.trim()).filter(Boolean),
            },
            schedule_matrix_json: row.schedule_matrix_json,
          })),
        }),
      });
      onChange(next);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Penugasan gagal disimpan");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className={`font-serif text-3xl ${weightOk ? "" : "text-destructive"}`}>{total.toFixed(2)}%</p>
          <p className="text-sm text-muted-foreground">Jumlah bobot harus 100 sebelum laporan diajukan.</p>
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          {PHASES.map((phase) => (
            <span key={phase} className={`rounded-full px-2.5 py-1 ${PHASE_CLASS[phase]}`}>
              {PHASE_LABEL[phase]}
            </span>
          ))}
        </div>
      </div>

      {weightFlags.map((flag) => (
        <FlagNote key={flag.id} flag={flag} />
      ))}
      {error && <p className="text-sm text-destructive">{error}</p>}

      <div className="overflow-x-auto rounded-lg border bg-card">
        <table className="w-full min-w-[920px] text-sm">
          <thead className="border-b text-left text-xs text-muted-foreground">
            <tr>
              <th className="px-3 py-3 font-medium">Tugas</th>
              <th className="px-3 py-3 font-medium">Bobot</th>
              {OFFSETS.map((offset) => (
                <th key={offset} className="px-3 py-3 font-medium" colSpan={4}>
                  {MONTH_LABEL[offset]}
                </th>
              ))}
            </tr>
            <tr className="border-b">
              <th />
              <th />
              {OFFSETS.map((offset) =>
                WEEKS.map((week) => (
                  <th key={`${offset}-${week}`} className="px-1 py-2 text-center font-medium">
                    {week}
                  </th>
                )),
              )}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id} className="border-b align-top last:border-0">
                <td className="min-w-64 px-3 py-3">
                  <Input
                    value={row.task_name}
                    disabled={!report.editable}
                    onChange={(event) => update(row.id, { task_name: event.target.value })}
                  />
                  <div className="mt-2 grid grid-cols-2 gap-2">
                    <select
                      className="h-8 rounded-md border bg-card px-2 text-xs"
                      value={row.task_type}
                      disabled={!report.editable}
                      onChange={(event) => update(row.id, { task_type: event.target.value as Assignment["task_type"] })}
                    >
                      {Object.entries(TASK_TYPE_LABEL).map(([value, label]) => (
                        <option key={value} value={value}>
                          {label}
                        </option>
                      ))}
                    </select>
                    <select
                      className="h-8 rounded-md border bg-card px-2 text-xs"
                      value={row.status_code}
                      disabled={!report.editable}
                      onChange={(event) => update(row.id, { status_code: event.target.value as Assignment["status_code"] })}
                    >
                      {Object.entries(ASSIGNMENT_STATUS_LABEL).map(([value, label]) => (
                        <option key={value} value={value}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="mt-2 grid gap-2">
                    <Input
                      className="h-8"
                      placeholder="DD"
                      value={row.team_members_json.DD}
                      disabled={!report.editable}
                      onChange={(event) =>
                        update(row.id, { team_members_json: { ...row.team_members_json, DD: event.target.value } })
                      }
                    />
                    <Input
                      className="h-8"
                      placeholder="AD"
                      value={row.team_members_json.AD}
                      disabled={!report.editable}
                      onChange={(event) =>
                        update(row.id, { team_members_json: { ...row.team_members_json, AD: event.target.value } })
                      }
                    />
                    <Input
                      className="h-8"
                      placeholder="Anggota, pisahkan dengan koma"
                      value={row.membersInput}
                      disabled={!report.editable}
                      onChange={(event) => update(row.id, { membersInput: event.target.value })}
                    />
                  </div>
                  <textarea
                    className="mt-2 min-h-16 w-full rounded-md border bg-card px-3 py-2 text-xs"
                    placeholder="Catatan kegiatan"
                    value={row.activity_log}
                    disabled={!report.editable}
                    onChange={(event) => update(row.id, { activity_log: event.target.value })}
                  />
                  {report.editable && (
                    <button
                      type="button"
                      className="mt-2 text-xs text-destructive"
                      onClick={() => setRows((current) => current.filter((item) => item.id !== row.id))}
                    >
                      Hapus baris
                    </button>
                  )}
                </td>
                <td className="px-3 py-3">
                  <Input
                    className="h-8 w-20"
                    type="number"
                    min={0}
                    max={100}
                    step="0.01"
                    value={row.weight_pct}
                    disabled={!report.editable}
                    onChange={(event) => update(row.id, { weight_pct: event.target.value })}
                  />
                </td>
                {OFFSETS.map((offset) =>
                  WEEKS.map((week) => {
                    const phase = row.schedule_matrix_json?.[offset]?.[week] ?? "empty";
                    return (
                      <td key={`${row.id}-${offset}-${week}`} className="px-1 py-3">
                        <button
                          type="button"
                          disabled={!report.editable}
                          title={PHASE_LABEL[phase]}
                          className={`h-8 w-8 rounded-md text-[10px] font-medium ${PHASE_CLASS[phase]}`}
                          onClick={() => cycle(row.id, offset, week)}
                        >
                          {week.replace("M", "")}
                        </button>
                      </td>
                    );
                  }),
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {report.editable && (
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            onClick={() =>
              setRows((current) => [
                ...current,
                {
                  id: `new-${crypto.randomUUID()}`,
                  task_name: "",
                  task_type: "P",
                  status_code: "NS",
                  team_members_json: { DD: "", AD: "", M: [] },
                  schedule_matrix_json: blankSchedule(),
                  membersInput: "",
                  weight_pct: 0,
                  activity_log: "",
                  issue_resolution: "",
                  pending_issue_plan: "",
                },
              ])
            }
          >
            Tambah tugas
          </Button>
          <Button disabled={busy} onClick={save}>
            Simpan penugasan
          </Button>
        </div>
      )}
    </div>
  );
}

function FlagNote({ flag }: { flag: ReportFlag }) {
  return (
    <p className={`text-sm ${flag.severity === "CRITICAL" ? "text-destructive" : "text-amber-950"}`}>
      <span className="font-medium">{RULE_LABEL[flag.rule_code] ?? flag.rule_code}. </span>
      {flag.message}
    </p>
  );
}
