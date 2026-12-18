"use client";

import { CalendarRange, ClipboardCheck, FileSpreadsheet, LayoutDashboard, LogOut, Table2, Users } from "lucide-react";
import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

import { useAuth } from "@/lib/auth";
import { ROLE_LABEL, canViewUsers, isAdmin } from "@/lib/labels";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/dashboard", label: "Dasbor", icon: LayoutDashboard, usersOnly: false, adminOnly: false },
  { href: "/periods", label: "Periode", icon: CalendarRange, usersOnly: false, adminOnly: false },
  { href: "/review", label: "Persetujuan", icon: ClipboardCheck, usersOnly: true, adminOnly: false },
  { href: "/team", label: "Rekap tim", icon: Table2, usersOnly: true, adminOnly: false },
  { href: "/import", label: "Impor Excel", icon: FileSpreadsheet, usersOnly: false, adminOnly: true },
  { href: "/users", label: "Pengguna", icon: Users, usersOnly: true, adminOnly: false },
];

export function AppShell({ children }: { children: ReactNode }) {
  const { user, ready, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (ready && !user) router.replace("/login");
  }, [ready, router, user]);

  if (!ready || !user) {
    return <main className="grid min-h-screen place-items-center text-sm text-muted-foreground">Memuat sesi…</main>;
  }

  const links = LINKS.filter((link) => {
    if (link.adminOnly && !isAdmin(user.role)) return false;
    if (link.usersOnly && !canViewUsers(user.role)) return false;
    return true;
  });

  return (
    <div className="min-h-screen md:grid md:grid-cols-[240px_1fr]">
      <aside className="bg-sidebar text-sidebar-foreground md:min-h-screen">
        <div className="flex items-center justify-between gap-4 px-5 py-5 md:block">
          <div>
            <p className="font-serif text-2xl tracking-tight">RekapPulse</p>
            <p className="mt-1 text-xs text-sidebar-foreground/70">Laporan personel bulanan</p>
          </div>
          <nav className="flex gap-1 md:mt-8 md:block md:space-y-1">
            {links.map((link) => {
              const Icon = link.icon;
              const active = pathname === link.href || pathname.startsWith(`${link.href}/`);
              return (
                <Link
                  key={link.href}
                  href={link.href}
                  className={cn(
                    "flex items-center gap-2 rounded-md px-3 py-2 text-sm",
                    active ? "bg-white/10 text-white" : "text-sidebar-foreground/75 hover:bg-white/5",
                  )}
                >
                  <Icon className="h-4 w-4" />
                  {link.label}
                </Link>
              );
            })}
          </nav>
        </div>
      </aside>
      <div className="min-w-0">
        <header className="flex items-center justify-between gap-4 border-b bg-card/80 px-5 py-3 backdrop-blur">
          <div>
            <p className="text-sm font-medium">{user.full_name}</p>
            <p className="text-xs text-muted-foreground">
              {user.employee_code} · {ROLE_LABEL[user.role]} · {user.division}
            </p>
          </div>
          <button
            type="button"
            className="inline-flex items-center gap-2 rounded-md px-3 py-2 text-sm text-muted-foreground hover:bg-muted"
            onClick={() => {
              logout();
              router.replace("/login");
            }}
          >
            <LogOut className="h-4 w-4" />
            Keluar
          </button>
        </header>
        <main className="mx-auto max-w-7xl px-5 py-6">{children}</main>
      </div>
    </div>
  );
}
