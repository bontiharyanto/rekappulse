"use client";

import { useEffect, useMemo, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, api, apiForm } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { isAdmin } from "@/lib/labels";
import type { Period } from "@/lib/types";

type Catalog = { fields: Record<string, string[]>; required: Record<string, string[]> };
type Inspect = { file_name: string; row_count: number; preview: string[][]; suggested_header_row: number };
type StagedRecord = {
  id: string;
  employee_code: string | null;
  full_name: string | null;
  record_date: string | null;
  raw_status: string | null;
  is_valid: boolean;
  parse_error: string | null;
};
type Batch = {
  id: string;
  file_name: string;
  source_category: string;
  status: "STAGED" | "COMMITTED";
  template_name: string;
  valid_count: number;
  invalid_count: number;
  records: StagedRecord[];
};

const CATEGORIES = [
  ["ABSENSI", "Absensi"],
  ["CUTI_SAKIT", "Cuti / sakit"],
  ["FORM_LEMBUR", "Form lembur"],
  ["FORM_PDDN", "Form perjalanan dinas"],
] as const;

const FIELD_LABEL: Record<string, string> = {
  employee_code: "Kode pegawai",
  record_date: "Tanggal",
  raw_status: "Status",
  clock_in: "Jam masuk",
  clock_out: "Jam pulang",
  overtime_hours: "Jam lembur",
  reference_no: "Nomor referensi",
  notes: "Catatan",
};

const HINTS: Record<string, string[]> = {
  employee_code: ["kode", "nip", "pegawai", "employee"],
  record_date: ["tanggal", "tgl", "date"],
  raw_status: ["status", "absen", "kehadiran"],
  clock_in: ["masuk", "datang", "clock in"],
  clock_out: ["pulang", "keluar", "clock out"],
  overtime_hours: ["lembur", "overtime", "jam"],
  reference_no: ["referensi", "nomor", "no."],
  notes: ["catatan", "keterangan", "uraian"],
};

function guess(field: string, headers: string[]) {
  const hints = HINTS[field] ?? [];
  return (
    headers.find((header) => hints.some((hint) => header.toLowerCase().includes(hint))) ??
    ""
  );
}

export default function ImportPage() {
  const { user } = useAuth();
  const [periods, setPeriods] = useState<Period[]>([]);
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [periodId, setPeriodId] = useState("");
  const [category, setCategory] = useState<(typeof CATEGORIES)[number][0]>("ABSENSI");
  const [templateName, setTemplateName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [inspect, setInspect] = useState<Inspect | null>(null);
  const [headerRow, setHeaderRow] = useState(0);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [staged, setStaged] = useState<Batch | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!user || !isAdmin(user.role)) return;
    Promise.all([api<Period[]>("/api/v1/periods"), api<Catalog>("/api/v1/excel/fields"), api<Batch[]>("/api/v1/excel/batches")])
      .then(([nextPeriods, nextCatalog, nextBatches]) => {
        setPeriods(nextPeriods);
        setCatalog(nextCatalog);
        setBatches(nextBatches);
        const open = nextPeriods.find((period) => period.status === "OPEN");
        if (open) setPeriodId(open.id);
      })
      .catch((err: Error) => setError(err.message));
  }, [user]);

  const headers = useMemo(() => {
    const row = inspect?.preview[headerRow] ?? [];
    return row.map((cell) => cell.trim()).filter(Boolean);
  }, [headerRow, inspect]);

  useEffect(() => {
    if (!catalog) return;
    const next: Record<string, string> = {};
    for (const field of catalog.fields[category] ?? []) next[field] = guess(field, headers);
    setMapping(next);
  }, [catalog, category, headers]);

  if (user && !isAdmin(user.role)) {
    return (
      <div>
        <h1 className="font-serif text-3xl">Impor Excel</h1>
        <p className="mt-3 text-sm text-muted-foreground">Hanya admin yang dapat mengunggah berkas sumber.</p>
      </div>
    );
  }

  async function readFile() {
    if (!file) return;
    setError(null);
    setStaged(null);
    setBusy(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const result = await apiForm<Inspect>("/api/v1/excel/inspect", form);
      setInspect(result);
      setHeaderRow(result.suggested_header_row);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Berkas tidak dapat dibaca");
    } finally {
      setBusy(false);
    }
  }

  async function stage() {
    if (!file || !periodId) return;
    setError(null);
    setBusy(true);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("period_id", periodId);
      form.append("source_category", category);
      form.append("header_row_index", String(headerRow));
      form.append("column_map", JSON.stringify(mapping));
      form.append("template_name", templateName);
      const batch = await apiForm<Batch>("/api/v1/excel/stage", form);
      setStaged(batch);
      setBatches(await api<Batch[]>("/api/v1/excel/batches"));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Gagal menata berkas");
    } finally {
      setBusy(false);
    }
  }

  async function commit(batchId: string) {
    setError(null);
    try {
      const batch = await api<Batch>(`/api/v1/excel/batches/${batchId}/commit`, { method: "POST" });
      setStaged(batch);
      setBatches(await api<Batch[]>("/api/v1/excel/batches"));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Komit ditolak");
    }
  }

  async function discard(batchId: string) {
    setError(null);
    try {
      await api(`/api/v1/excel/batches/${batchId}`, { method: "DELETE" });
      setStaged(null);
      setBatches(await api<Batch[]>("/api/v1/excel/batches"));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Batch tidak dapat dihapus");
    }
  }

  const required = new Set(catalog?.required[category] ?? []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-3xl tracking-tight">Impor Excel</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Pilih baris header, petakan kolom, tinjau lencana validasi, lalu komit ke periode.
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          {[
            ["/templates/template-absensi.xlsx", "Template absensi"],
            ["/templates/template-cuti-sakit.xlsx", "Template cuti / sakit"],
            ["/templates/template-lembur.xlsx", "Template lembur"],
            ["/templates/template-pddn.xlsx", "Template PDDN"],
          ].map(([href, label]) => (
            <a key={href} href={href} className="rounded-md border bg-card px-3 py-1.5 text-sm hover:bg-muted">
              {label}
            </a>
          ))}
        </div>
      </div>
      {error && <p className="text-sm text-destructive">{error}</p>}
      <Card>
        <CardHeader>
          <CardTitle>Berkas sumber</CardTitle>
          <CardDescription>Format .xlsx atau .csv, maksimal 10 MB.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 md:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="period">Periode</Label>
            <select id="period" className="flex h-10 w-full rounded-md border bg-card px-3 text-sm" value={periodId} onChange={(event) => setPeriodId(event.target.value)}>
              {periods.map((period) => (
                <option key={period.id} value={period.id}>
                  {period.name}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="category">Kategori</Label>
            <select id="category" className="flex h-10 w-full rounded-md border bg-card px-3 text-sm" value={category} onChange={(event) => setCategory(event.target.value as typeof category)}>
              {CATEGORIES.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="template">Nama template</Label>
            <Input id="template" value={templateName} placeholder="Opsional" onChange={(event) => setTemplateName(event.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="file">Berkas</Label>
            <Input
              id="file"
              type="file"
              accept=".xlsx,.csv"
              onChange={(event) => {
                setFile(event.target.files?.[0] ?? null);
                setInspect(null);
                setStaged(null);
              }}
            />
          </div>
          <div className="md:col-span-2">
            <Button onClick={readFile} disabled={!file || busy}>
              Baca berkas
            </Button>
          </div>
        </CardContent>
      </Card>

      {inspect && (
        <Card>
          <CardHeader>
            <CardTitle>Baris header</CardTitle>
            <CardDescription>
              {inspect.file_name} · {inspect.row_count} baris. Klik baris yang berisi nama kolom.
            </CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-xs">
              <tbody>
                {inspect.preview.map((row, index) => (
                  <tr
                    key={index}
                    className={index === headerRow ? "bg-primary/10" : "cursor-pointer hover:bg-muted"}
                    onClick={() => setHeaderRow(index)}
                  >
                    <td className="px-2 py-1 text-muted-foreground">{index + 1}</td>
                    {row.map((cell, cellIndex) => (
                      <td key={cellIndex} className="px-2 py-1">
                        {cell || "—"}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="mt-4 grid gap-3 md:grid-cols-2">
              {(catalog?.fields[category] ?? []).map((field) => (
                <div key={field} className="space-y-1.5">
                  <Label>
                    {FIELD_LABEL[field] ?? field}
                    {required.has(field) ? " *" : ""}
                  </Label>
                  <select
                    className="flex h-10 w-full rounded-md border bg-card px-3 text-sm"
                    value={mapping[field] ?? ""}
                    onChange={(event) => setMapping((current) => ({ ...current, [field]: event.target.value }))}
                  >
                    <option value="">Tidak dipetakan</option>
                    {headers.map((header) => (
                      <option key={header} value={header}>
                        {header}
                      </option>
                    ))}
                  </select>
                </div>
              ))}
            </div>
            <Button className="mt-4" onClick={stage} disabled={busy || !periodId}>
              Pratinjau baris
            </Button>
          </CardContent>
        </Card>
      )}

      {staged && (
        <Card>
          <CardHeader className="flex-row items-start justify-between">
            <div>
              <CardTitle>{staged.template_name}</CardTitle>
              <CardDescription>
                {staged.valid_count} valid · {staged.invalid_count} ditolak
              </CardDescription>
            </div>
            <div className="flex gap-2">
              {staged.status === "STAGED" && (
                <>
                  <Button variant="outline" size="sm" onClick={() => discard(staged.id)}>
                    Buang
                  </Button>
                  <Button size="sm" onClick={() => commit(staged.id)} disabled={staged.invalid_count > 0}>
                    Komit
                  </Button>
                </>
              )}
              {staged.status === "COMMITTED" && <Badge variant="success">Tersimpan</Badge>}
            </div>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead className="border-b text-xs uppercase tracking-wide text-muted-foreground">
                <tr>
                  <th className="px-3 py-2 font-medium">Pegawai</th>
                  <th className="px-3 py-2 font-medium">Tanggal</th>
                  <th className="px-3 py-2 font-medium">Status</th>
                  <th className="px-3 py-2 font-medium">Validasi</th>
                </tr>
              </thead>
              <tbody>
                {staged.records.map((record) => (
                  <tr key={record.id} className="border-b last:border-0">
                    <td className="px-3 py-2">
                      <p>{record.full_name ?? record.employee_code ?? "—"}</p>
                    </td>
                    <td className="px-3 py-2">{record.record_date ?? "—"}</td>
                    <td className="px-3 py-2">{record.raw_status ?? "—"}</td>
                    <td className="px-3 py-2">
                      {record.is_valid ? (
                        <Badge variant="success">Valid</Badge>
                      ) : (
                        <Badge variant="danger">{record.parse_error}</Badge>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Batch periode</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-sm">
          {batches.length === 0 && <p className="text-muted-foreground">Belum ada unggahan.</p>}
          {batches.map((batch) => (
            <div key={batch.id} className="flex flex-wrap items-center justify-between gap-2 border-b py-2 last:border-0">
              <div>
                <p className="font-medium">{batch.file_name}</p>
                <p className="text-muted-foreground">
                  {batch.source_category} · {batch.valid_count} valid · {batch.invalid_count} ditolak
                </p>
              </div>
              <Badge variant={batch.status === "COMMITTED" ? "success" : "warning"}>
                {batch.status === "COMMITTED" ? "Komit" : "Menunggu"}
              </Badge>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
