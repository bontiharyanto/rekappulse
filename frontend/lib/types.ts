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
