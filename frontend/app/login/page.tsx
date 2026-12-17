"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { User } from "@/lib/types";

const schema = z.object({
  email: z.string().email("Masukkan email yang valid"),
  password: z.string().min(1, "Kata sandi wajib diisi"),
});

type FormValues = z.infer<typeof schema>;

const DEMO = [
  ["Admin", "admin@rekappulse.id"],
  ["Reviewer L1", "reviewer@rekappulse.id"],
  ["Project Manager", "pm@rekappulse.id"],
  ["Personel", "andi@rekappulse.id"],
];

export default function LoginPage() {
  const router = useRouter();
  const { user, ready, setSession } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { email: "admin@rekappulse.id", password: "RekapPulse!2026" },
  });

  useEffect(() => {
    if (ready && user) router.replace("/dashboard");
  }, [ready, router, user]);

  async function onSubmit(values: FormValues) {
    setError(null);
    try {
      const token = await api<{ access_token: string }>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify(values),
      });
      localStorage.setItem("rekappulse.token", token.access_token);
      const profile = await api<User>("/api/v1/auth/me");
      setSession(token.access_token, profile);
      router.replace("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Gagal masuk");
    }
  }

  return (
    <main className="grid min-h-screen lg:grid-cols-[1.1fr_0.9fr]">
      <section className="hidden bg-sidebar px-12 py-14 text-sidebar-foreground lg:flex lg:flex-col lg:justify-between">
        <div>
          <p className="text-xs uppercase tracking-[0.22em] text-sidebar-foreground/60">RekapPulse</p>
          <h1 className="mt-6 max-w-md font-serif text-5xl leading-tight">
            Rekap bulanan yang bisa dicocokkan dengan berkas Excel.
          </h1>
          <p className="mt-6 max-w-md text-sm leading-6 text-sidebar-foreground/75">
            Periode 10 sampai 9, penugasan berbobot, absensi harian, dan jejak persetujuan disimpan dalam satu
            tenant. Milestone ini membuka akun, peran, dan periode pelaporan.
          </p>
        </div>
        <div className="max-w-md rounded-lg border border-white/10 bg-white/5 p-4 text-sm">
          <p className="font-medium">Akun demo</p>
          <p className="mt-1 text-sidebar-foreground/70">Kata sandi bersama: RekapPulse!2026</p>
          <ul className="mt-3 space-y-1 text-sidebar-foreground/85">
            {DEMO.map(([role, email]) => (
              <li key={email}>
                {role} · {email}
              </li>
            ))}
          </ul>
        </div>
      </section>
      <section className="flex items-center px-6 py-12">
        <form onSubmit={form.handleSubmit(onSubmit)} className="mx-auto w-full max-w-sm space-y-5" noValidate>
          <div>
            <p className="font-serif text-3xl">Masuk</p>
            <p className="mt-2 text-sm text-muted-foreground lg:hidden">Demo: admin@rekappulse.id / RekapPulse!2026</p>
          </div>
          <div className="space-y-2">
            <Label htmlFor="email">Email</Label>
            <Input id="email" type="email" autoComplete="username" {...form.register("email")} />
            {form.formState.errors.email && (
              <p className="text-sm text-destructive">{form.formState.errors.email.message}</p>
            )}
          </div>
          <div className="space-y-2">
            <Label htmlFor="password">Kata sandi</Label>
            <Input id="password" type="password" autoComplete="current-password" {...form.register("password")} />
            {form.formState.errors.password && (
              <p className="text-sm text-destructive">{form.formState.errors.password.message}</p>
            )}
          </div>
          {error && <p className="text-sm text-destructive">{error}</p>}
          <Button type="submit" className="w-full" disabled={form.formState.isSubmitting}>
            {form.formState.isSubmitting ? "Memeriksa…" : "Masuk"}
          </Button>
        </form>
      </section>
    </main>
  );
}
