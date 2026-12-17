"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import type { ReactNode } from "react";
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
import { ROLE_LABEL, canViewUsers, isAdmin } from "@/lib/labels";
import type { Role, User } from "@/lib/types";

const ROLES = Object.keys(ROLE_LABEL) as Role[];

const schema = z.object({
  employee_code: z.string().min(2).max(32).regex(/^[A-Za-z0-9._-]+$/, "Kode hanya huruf, angka, titik, garis, atau garis bawah"),
  full_name: z.string().min(2, "Nama terlalu pendek"),
  email: z.string().email("Email tidak valid"),
  password: z.string().min(8, "Minimal 8 karakter"),
  role: z.enum(["PERSONNEL", "ADMIN", "REVIEWER_L1", "PROJECT_MANAGER"]),
  job_title: z.string().min(2),
  division: z.string().min(2),
});

type FormValues = z.infer<typeof schema>;

export default function UsersPage() {
  const { user } = useAuth();
  const [users, setUsers] = useState<User[]>([]);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      employee_code: "",
      full_name: "",
      email: "",
      password: "",
      role: "PERSONNEL",
      job_title: "",
      division: "",
    },
  });

  async function load() {
    const rows = await api<User[]>("/api/v1/users");
    setUsers(rows);
  }

  useEffect(() => {
    if (!user) return;
    if (!canViewUsers(user.role)) return;
    load().catch((err: Error) => setError(err.message));
  }, [user]);

  async function onCreate(values: FormValues) {
    setError(null);
    try {
      await api("/api/v1/users", { method: "POST", body: JSON.stringify(values) });
      form.reset({ ...form.getValues(), employee_code: "", full_name: "", email: "", password: "" });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Gagal membuat pengguna");
    }
  }

  async function toggleActive(target: User) {
    setError(null);
    try {
      await api(`/api/v1/users/${target.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !target.is_active }),
      });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Gagal mengubah status akun");
    }
  }

  if (user && !canViewUsers(user.role)) {
    return (
      <div>
        <h1 className="font-serif text-3xl">Pengguna</h1>
        <p className="mt-3 text-sm text-muted-foreground">Daftar pengguna hanya tersedia untuk admin, reviewer, dan project manager.</p>
      </div>
    );
  }

  const admin = user ? isAdmin(user.role) : false;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-3xl tracking-tight">Pengguna</h1>
        <p className="mt-1 text-sm text-muted-foreground">Peran menentukan siapa yang melihat laporan dan siapa yang mengelola periode.</p>
      </div>
      {error && <p className="text-sm text-destructive">{error}</p>}
      <div className="grid gap-4 xl:grid-cols-[1fr_320px]">
        <Card>
          <CardContent className="overflow-x-auto p-0">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead className="border-b text-xs uppercase tracking-wide text-muted-foreground">
                <tr>
                  <th className="px-4 py-3 font-medium">Pegawai</th>
                  <th className="px-4 py-3 font-medium">Peran</th>
                  <th className="px-4 py-3 font-medium">Divisi</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                </tr>
              </thead>
              <tbody>
                {users.map((row) => (
                  <tr key={row.id} className="border-b last:border-0">
                    <td className="px-4 py-3">
                      <p className="font-medium">{row.full_name}</p>
                      <p className="text-xs text-muted-foreground">
                        {row.employee_code} · {row.email}
                      </p>
                    </td>
                    <td className="px-4 py-3">{ROLE_LABEL[row.role]}</td>
                    <td className="px-4 py-3">
                      <p>{row.division}</p>
                      <p className="text-xs text-muted-foreground">{row.job_title}</p>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <Badge variant={row.is_active ? "success" : "danger"}>{row.is_active ? "Aktif" : "Nonaktif"}</Badge>
                        {admin && row.id !== user?.id && (
                          <Button variant="ghost" size="sm" onClick={() => toggleActive(row)}>
                            {row.is_active ? "Nonaktifkan" : "Aktifkan"}
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
        {admin && (
          <Card>
            <CardHeader>
              <CardTitle>Pengguna baru</CardTitle>
              <CardDescription>Kata sandi disimpan sebagai hash bcrypt.</CardDescription>
            </CardHeader>
            <CardContent>
              <form className="space-y-3" onSubmit={form.handleSubmit(onCreate)}>
                <Field label="Kode" error={form.formState.errors.employee_code?.message}>
                  <Input {...form.register("employee_code")} />
                </Field>
                <Field label="Nama" error={form.formState.errors.full_name?.message}>
                  <Input {...form.register("full_name")} />
                </Field>
                <Field label="Email" error={form.formState.errors.email?.message}>
                  <Input type="email" {...form.register("email")} />
                </Field>
                <Field label="Kata sandi" error={form.formState.errors.password?.message}>
                  <Input type="password" {...form.register("password")} />
                </Field>
                <Field label="Peran" error={form.formState.errors.role?.message}>
                  <select
                    className="flex h-10 w-full rounded-md border bg-card px-3 text-sm"
                    {...form.register("role")}
                  >
                    {ROLES.map((role) => (
                      <option key={role} value={role}>
                        {ROLE_LABEL[role]}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label="Jabatan" error={form.formState.errors.job_title?.message}>
                  <Input {...form.register("job_title")} />
                </Field>
                <Field label="Divisi" error={form.formState.errors.division?.message}>
                  <Input {...form.register("division")} />
                </Field>
                <Button type="submit" className="w-full" disabled={form.formState.isSubmitting}>
                  Simpan pengguna
                </Button>
              </form>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}

function Field({ label, error, children }: { label: string; error?: string; children: ReactNode }) {
  return (
    <div className="space-y-1.5">
      <Label>{label}</Label>
      {children}
      {error && <p className="text-xs text-destructive">{error}</p>}
    </div>
  );
}
