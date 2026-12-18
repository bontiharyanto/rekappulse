export type Role = "PERSONNEL" | "ADMIN" | "REVIEWER_L1" | "PROJECT_MANAGER";

export type User = {
  id: string;
  employee_code: string;
  full_name: string;
  email: string;
  role: Role;
  job_title: string;
  division: string;
  is_active: boolean;
  created_at: string;
};

export type Period = {
  id: string;
  name: string;
  start_date: string;
  end_date: string;
  status: "OPEN" | "CLOSED";
  holidays_json: string[];
  created_at: string;
  updated_at: string;
};

export type Phase = "empty" | "plan" | "progress" | "done" | "issue";

export type ScheduleMatrix = Record<"-1" | "0" | "1", Record<"M1" | "M2" | "M3" | "M4", Phase>>;

export type TeamMembers = {
  DD: string;
  AD: string;
  M: string[];
};

export type Assignment = {
  id: string;
  task_name: string;
  task_type: "P" | "A" | "R";
  status_code: "DONE" | "AS" | "OS" | "BS" | "NS";
  team_members_json: TeamMembers;
  schedule_matrix_json: ScheduleMatrix;
  weight_pct: string | number;
  activity_log: string;
  issue_resolution: string;
  pending_issue_plan: string;
};

export type DailyLog = {
  id: string;
  log_date: string;
  day_status: "WFO" | "WFH" | "PDDN" | "CUTI" | "SAKIT" | "LIBUR";
  clock_in: string | null;
  clock_out: string | null;
  overtime_start: string | null;
  overtime_hours: string | number;
  daily_activity_notes: string;
};

export type ReportFlag = {
  id: string;
  report_id: string;
  daily_log_id: string | null;
  rule_code: string;
  severity: "WARNING" | "CRITICAL";
  message: string;
  is_resolved: boolean;
  personnel_clarification: string | null;
};

export type ReportDetail = {
  id: string;
  user_id: string;
  period_id: string;
  owner_name: string;
  employee_code: string;
  division: string;
  job_title: string;
  period_name: string;
  period_start: string;
  period_end: string;
  holidays: string[];
  status: ReportSummary["status"];
  editable: boolean;
  can_clarify: boolean;
  can_resolve: boolean;
  weight_total: string | number;
  assignments: Assignment[];
  daily_logs: DailyLog[];
  flags: ReportFlag[];
};

export type ReportSummary = {
  id: string;
  user_id: string;
  period_id: string;
  owner_name: string;
  period_name: string;
  status: "DRAFT" | "SUBMITTED" | "NEED_REVISION" | "REVIEWED_L1" | "APPROVED";
  submitted_at: string | null;
  approved_at: string | null;
  locked_at: string | null;
};
