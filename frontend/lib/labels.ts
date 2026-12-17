import type { ReportSummary, Role } from "@/lib/types";

export const ROLE_LABEL: Record<Role, string> = {
  PERSONNEL: "Personel",
  ADMIN: "Admin",
  REVIEWER_L1: "Reviewer L1",
  PROJECT_MANAGER: "Project Manager",
};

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

export function formatDate(value: string) {
  return new Intl.DateTimeFormat("id-ID", {
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(new Date(`${value}T00:00:00`));
}
