"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, isAdmin } from "@/lib/labels";
import type { Period } from "@/lib/types";

const schema = z
  .object({
    name: z.string().min(3, "Nama minimal 3 karakter").max(160),
    start_date: z.string().min(1, "Tanggal mulai wajib diisi"),
    end_date: z.string().min(1, "Tanggal selesai wajib diisi"),
    holidays: z.string().refine((value) => {
      const parts = value
        .split(",")
        .map((part) => part.trim())
        .filter(Boolean);
      return parts.every((part) => /^\d{4}-\d{2}-\d{2}$/.test(part));
    }, "Pisahkan tanggal libur dengan koma, format YYYY-MM-DD"),
  })
  .refine((value) => value.end_date >= value.start_date, {
    message: "Tanggal selesai harus sama atau setelah tanggal mulai",
    path: ["end_date"],
  });

type FormValues = z.infer<typeof schema>;

function parseHolidays(value: string) {
  return value
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean);
}

export default function PeriodsPage() {
  const { user } = useAuth();
  const [periods, setPeriods] = useState<Period[]>([]);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", start_date: "", end_date: "", holidays: "" },
  });

  async function load() {
    const rows = await api<Period[]>("/api/v1/periods");
    setPeriods(rows);
  }

  useEffect(() => {
    if (!user) return;
    load().catch((err: Error) => setError(err.message));
  }, [user]);

  async function onCreate(values: FormValues) {
    setError(null);
    try {
      await api<Period>("/api/v1/periods", {
        method: "POST",
        body: JSON.stringify({
          name: values.name,
          start_date: values.start_date,
          end_date: values.end_date,
          holidays: parseHolidays(values.holidays),
          status: "OPEN",
        }),
      });
      form.reset();
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Gagal menyimpan periode");
    }
  }

  async function toggle(period: Period) {
    setError(null);
    try {
      await api(`/api/v1/periods/${period.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: period.status === "OPEN" ? "CLOSED" : "OPEN" }),
      });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Gagal mengubah status");
    }
  }

  const admin = user ? isAdmin(user.role) : false;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-3xl tracking-tight">Periode pelaporan</h1>
        <p className="mt-1 text-sm text-muted-foreground">Jendela rekap, misalnya 10 September sampai 9 Oktober, beserta hari libur.</p>
      </div>
      {error && <p className="text-sm text-destructive">{error}</p>}
      <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
        <div className="space-y-3">
          {periods.length === 0 && <p className="text-sm text-muted-foreground">Belum ada periode.</p>}
          {periods.map((period) => (
            <Card key={period.id}>
              <CardHeader className="flex-row items-start justify-between gap-3 space-y-0">
                <div>
                  <CardTitle>{period.name}</CardTitle>
                  <CardDescription>
                    {formatDate(period.start_date)} – {formatDate(period.end_date)}
                  </CardDescription>
                </div>
                <Badge variant={period.status === "OPEN" ? "success" : "muted"}>{period.status === "OPEN" ? "Terbuka" : "Ditutup"}</Badge>
              </CardHeader>
              <CardContent className="flex flex-wrap items-center justify-between gap-3 text-sm">
                <p className="text-muted-foreground">
                  Libur: {period.holidays_json.length === 0 ? "—" : period.holidays_json.join(", ")}
                </p>
                {admin && (
                  <Button variant="outline" size="sm" onClick={() => toggle(period)}>
                    {period.status === "OPEN" ? "Tutup periode" : "Buka kembali"}
                  </Button>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
        {admin && (
          <Card>
            <CardHeader>
              <CardTitle>Periode baru</CardTitle>
              <CardDescription>Hanya admin yang dapat menambah atau menutup periode.</CardDescription>
            </CardHeader>
            <CardContent>
              <form className="space-y-3" onSubmit={form.handleSubmit(onCreate)}>
                <div className="space-y-1.5">
                  <Label htmlFor="name">Nama</Label>
                  <Input id="name" {...form.register("name")} />
                  {form.formState.errors.name && <p className="text-xs text-destructive">{form.formState.errors.name.message}</p>}
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="start_date">Mulai</Label>
                    <Input id="start_date" type="date" {...form.register("start_date")} />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="end_date">Selesai</Label>
                    <Input id="end_date" type="date" {...form.register("end_date")} />
                  </div>
                </div>
                {form.formState.errors.end_date && (
                  <p className="text-xs text-destructive">{form.formState.errors.end_date.message}</p>
                )}
                <div className="space-y-1.5">
                  <Label htmlFor="holidays">Hari libur</Label>
                  <Input id="holidays" placeholder="2026-09-28, 2026-10-02" {...form.register("holidays")} />
                  {form.formState.errors.holidays && (
                    <p className="text-xs text-destructive">{form.formState.errors.holidays.message}</p>
                  )}
                </div>
                <Button type="submit" className="w-full" disabled={form.formState.isSubmitting}>
                  Simpan periode
                </Button>
              </form>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
