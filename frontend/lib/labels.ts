import type { ReportSummary, Role } from "@/lib/types";

export const ROLE_LABEL: Record<Role, string> = {
  PERSONNEL: "Personel",
  ADMIN: "Admin",
  REVIEWER_L1: "Reviewer L1",
  PROJECT_MANAGER: "Project Manager",
};

export const APPROVAL_ACTION_LABEL = {
  SUBMIT: "Diajukan",
  REQUEST_REVISION: "Minta revisi",
  APPROVE_L1: "Disetujui level 1",
  APPROVE_FINAL: "Disetujui akhir",
} as const;

export const REPORT_STATUS_LABEL: Record<ReportSummary["status"], string> = {
  DRAFT: "Draf",
  SUBMITTED: "Diajukan",
  NEED_REVISION: "Perlu revisi",
  REVIEWED_L1: "Direview L1",
  APPROVED: "Disetujui",
};

export function isAdmin(role: Role) {
  return role === "ADMIN";
}

export function canViewUsers(role: Role) {
  return role === "ADMIN" || role === "REVIEWER_L1" || role === "PROJECT_MANAGER";
}

export const TASK_TYPE_LABEL = {
  P: "P · Proyek",
  A: "A · Aktivitas",
  R: "R · Rutin",
} as const;

export const ASSIGNMENT_STATUS_LABEL = {
  DONE: "Selesai",
  AS: "Lebih cepat",
  OS: "Sesuai jadwal",
  BS: "Terlambat",
  NS: "Belum mulai",
} as const;

export const DAY_STATUS_LABEL = {
  WFO: "WFO",
  WFH: "WFH",
  PDDN: "PDDN",
  CUTI: "Cuti",
  SAKIT: "Sakit",
  LIBUR: "Libur",
} as const;

export const PHASES = ["empty", "plan", "progress", "done", "issue"] as const;

export const PHASE_LABEL: Record<(typeof PHASES)[number], string> = {
  empty: "Kosong",
  plan: "Rencana",
  progress: "Berjalan",
  done: "Selesai",
  issue: "Isu",
};

export const RULE_LABEL: Record<string, string> = {
  ATTENDANCE_MISMATCH: "Absensi",
  LEAVE_CONFLICT: "Cuti / sakit",
  OVERTIME_UNVERIFIED: "Lembur",
  PDDN_MISMATCH: "PDDN",
  WEIGHT_SUM_INVALID: "Bobot",
};

export function formatDate(value: string) {
  return new Intl.DateTimeFormat("id-ID", {
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(new Date(`${value}T00:00:00`));
}
