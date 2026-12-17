"""Initial RekapPulse schema.

Creates the personnel-report domain, row locks for submitted assignment and
attendance lines, and append-only audit and approval history.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ENUMS = {
    "user_role": ("PERSONNEL", "ADMIN", "REVIEWER_L1", "PROJECT_MANAGER"),
    "period_status": ("OPEN", "CLOSED"),
    "report_status": ("DRAFT", "SUBMITTED", "NEED_REVISION", "REVIEWED_L1", "APPROVED"),
    "task_type": ("P", "A", "R"),
    "assignment_status": ("DONE", "AS", "OS", "BS", "NS"),
    "day_status": ("WFO", "WFH", "PDDN", "CUTI", "SAKIT", "LIBUR"),
    "source_category": ("ABSENSI", "CUTI_SAKIT", "FORM_LEMBUR", "FORM_PDDN"),
    "batch_status": ("STAGED", "COMMITTED"),
    "flag_severity": ("WARNING", "CRITICAL"),
    "approval_action": ("SUBMIT", "REQUEST_REVISION", "APPROVE_L1", "APPROVE_FINAL"),
}


def _enum(name: str) -> postgresql.ENUM:
    return postgresql.ENUM(*ENUMS[name], name=name, create_type=False)


def upgrade() -> None:
    bind = op.get_bind()
    for name, values in ENUMS.items():
        postgresql.ENUM(*values, name=name).create(bind, checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("employee_code", sa.String(length=32), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", _enum("user_role"), nullable=False),
        sa.Column("job_title", sa.String(length=120), nullable=False),
        sa.Column("division", sa.String(length=120), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("employee_code", name="uq_users_employee_code"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_role", "users", ["role"])

    op.create_table(
        "reporting_periods",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("status", _enum("period_status"), server_default=sa.text("'OPEN'::period_status"), nullable=False),
        sa.Column("holidays_json", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("end_date >= start_date", name="ck_reporting_periods_date_range"),
        sa.PrimaryKeyConstraint("id", name="pk_reporting_periods"),
    )
    op.create_index("ix_reporting_periods_status", "reporting_periods", ["status"])

    op.create_table(
        "monthly_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("period_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", _enum("report_status"), server_default=sa.text("'DRAFT'::report_status"), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_monthly_reports_user_id_users"),
        sa.ForeignKeyConstraint(["period_id"], ["reporting_periods.id"], name="fk_monthly_reports_period_id_reporting_periods"),
        sa.PrimaryKeyConstraint("id", name="pk_monthly_reports"),
        sa.UniqueConstraint("user_id", "period_id", name="uq_monthly_reports_user_period"),
    )
    op.create_index("ix_monthly_reports_period_id", "monthly_reports", ["period_id"])
    op.create_index("ix_monthly_reports_status", "monthly_reports", ["status"])

    op.create_table(
        "report_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_name", sa.String(length=255), nullable=False),
        sa.Column("task_type", _enum("task_type"), nullable=False),
        sa.Column("status_code", _enum("assignment_status"), nullable=False),
        sa.Column("team_members_json", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("schedule_matrix_json", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("weight_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("activity_log", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column("issue_resolution", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column("pending_issue_plan", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.CheckConstraint("weight_pct >= 0 AND weight_pct <= 100", name="ck_report_assignments_weight_pct"),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["monthly_reports.id"],
            name="fk_report_assignments_report_id_monthly_reports",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_report_assignments"),
    )
    op.create_index("ix_report_assignments_report_id", "report_assignments", ["report_id"])

    op.create_table(
        "daily_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("log_date", sa.Date(), nullable=False),
        sa.Column("day_status", _enum("day_status"), nullable=False),
        sa.Column("clock_in", sa.Time(), nullable=True),
        sa.Column("clock_out", sa.Time(), nullable=True),
        sa.Column("overtime_start", sa.Time(), nullable=True),
        sa.Column("overtime_hours", sa.Numeric(5, 2), server_default=sa.text("0"), nullable=False),
        sa.Column("daily_activity_notes", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.CheckConstraint("overtime_hours >= 0", name="ck_daily_logs_overtime_hours"),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["monthly_reports.id"],
            name="fk_daily_logs_report_id_monthly_reports",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_daily_logs"),
        sa.UniqueConstraint("report_id", "log_date", name="uq_daily_logs_report_date"),
    )

    op.create_table(
        "excel_mapping_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("source_category", _enum("source_category"), nullable=False),
        sa.Column("column_map_json", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("header_row_index", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.CheckConstraint("header_row_index >= 0", name="ck_excel_mapping_templates_header_row"),
        sa.PrimaryKeyConstraint("id", name="pk_excel_mapping_templates"),
    )

    op.create_table(
        "uploaded_excel_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("period_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("template_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_category", _enum("source_category"), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("file_hash", sa.String(length=64), nullable=False),
        sa.Column("status", _enum("batch_status"), server_default=sa.text("'STAGED'::batch_status"), nullable=False),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["period_id"], ["reporting_periods.id"], name="fk_uploaded_excel_batches_period_id_reporting_periods"),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["excel_mapping_templates.id"],
            name="fk_uploaded_excel_batches_template_id_excel_mapping_templates",
        ),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], name="fk_uploaded_excel_batches_uploaded_by_users"),
        sa.PrimaryKeyConstraint("id", name="pk_uploaded_excel_batches"),
    )
    op.create_index("ix_uploaded_excel_batches_period_id", "uploaded_excel_batches", ["period_id"])
    op.create_index("ix_uploaded_excel_batches_template_id", "uploaded_excel_batches", ["template_id"])
    op.create_index("ix_uploaded_excel_batches_file_hash", "uploaded_excel_batches", ["file_hash"])

    op.create_table(
        "external_excel_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("record_date", sa.Date(), nullable=True),
        sa.Column("source_category", _enum("source_category"), nullable=False),
        sa.Column("raw_status", sa.String(length=64), nullable=True),
        sa.Column("clock_in", sa.Time(), nullable=True),
        sa.Column("clock_out", sa.Time(), nullable=True),
        sa.Column("overtime_hours", sa.Numeric(5, 2), nullable=True),
        sa.Column("reference_no", sa.String(length=64), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_valid", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("parse_error", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["uploaded_excel_batches.id"],
            name="fk_external_excel_records_batch_id_uploaded_excel_batches",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_external_excel_records_user_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_external_excel_records"),
    )
    op.create_index("ix_external_excel_records_batch_id", "external_excel_records", ["batch_id"])
    op.create_index(
        "ix_external_excel_records_lookup",
        "external_excel_records",
        ["source_category", "user_id", "record_date"],
    )

    op.create_table(
        "reconciliation_flags",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("daily_log_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("rule_code", sa.String(length=64), nullable=False),
        sa.Column("severity", _enum("flag_severity"), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("personnel_clarification", sa.Text(), nullable=True),
        sa.Column("is_resolved", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("resolved_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["monthly_reports.id"],
            name="fk_reconciliation_flags_report_id_monthly_reports",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["daily_log_id"],
            ["daily_logs.id"],
            name="fk_reconciliation_flags_daily_log_id_daily_logs",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by"],
            ["users.id"],
            name="fk_reconciliation_flags_resolved_by_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_reconciliation_flags"),
    )
    op.create_index("ix_reconciliation_flags_report_id", "reconciliation_flags", ["report_id"])
    op.create_index("ix_reconciliation_flags_daily_log_id", "reconciliation_flags", ["daily_log_id"])

    op.create_table(
        "approval_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("step_level", sa.Integer(), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", _enum("approval_action"), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("line_item_ref", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("step_level >= 1", name="ck_approval_logs_step_level"),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["monthly_reports.id"],
            name="fk_approval_logs_report_id_monthly_reports",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], name="fk_approval_logs_actor_id_users"),
        sa.PrimaryKeyConstraint("id", name="pk_approval_logs"),
    )
    op.create_index("ix_approval_logs_report_id", "approval_logs", ["report_id"])

    op.create_table(
        "audit_trails",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("entity_name", sa.String(length=64), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("changed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("old_value_json", postgresql.JSONB(), nullable=True),
        sa.Column("new_value_json", postgresql.JSONB(), nullable=True),
        sa.Column("changed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["changed_by"],
            ["users.id"],
            name="fk_audit_trails_changed_by_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_audit_trails"),
    )
    op.create_index("ix_audit_trails_entity", "audit_trails", ["entity_name", "entity_id"])

    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_row_mutation()
        RETURNS trigger AS $$
        BEGIN
          RAISE EXCEPTION '% is append-only', TG_TABLE_NAME
            USING ERRCODE = 'check_violation';
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_audit_trails_append_only
        BEFORE UPDATE OR DELETE ON audit_trails
        FOR EACH ROW EXECUTE FUNCTION forbid_row_mutation()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_approval_logs_append_only
        BEFORE UPDATE OR DELETE ON approval_logs
        FOR EACH ROW EXECUTE FUNCTION forbid_row_mutation()
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_report_owner_change()
        RETURNS trigger AS $$
        BEGIN
          IF NEW.user_id IS DISTINCT FROM OLD.user_id
             OR NEW.period_id IS DISTINCT FROM OLD.period_id THEN
            RAISE EXCEPTION 'report user_id and period_id are immutable'
              USING ERRCODE = 'check_violation';
          END IF;
          RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_monthly_reports_owner_immutable
        BEFORE UPDATE ON monthly_reports
        FOR EACH ROW EXECUTE FUNCTION forbid_report_owner_change()
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_locked_report_child_edit()
        RETURNS trigger AS $$
        DECLARE
          parent_status report_status;
          parent_id uuid;
        BEGIN
          IF TG_OP = 'DELETE' THEN
            parent_id := OLD.report_id;
          ELSE
            parent_id := NEW.report_id;
          END IF;

          SELECT status INTO parent_status FROM monthly_reports WHERE id = parent_id;
          IF parent_status IS NOT NULL AND parent_status NOT IN ('DRAFT', 'NEED_REVISION') THEN
            RAISE EXCEPTION 'monthly report % cannot be edited while status is %', parent_id, parent_status
              USING ERRCODE = 'check_violation';
          END IF;

          IF TG_OP = 'DELETE' THEN
            RETURN OLD;
          END IF;
          RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_report_assignments_lock
        BEFORE INSERT OR UPDATE OR DELETE ON report_assignments
        FOR EACH ROW EXECUTE FUNCTION forbid_locked_report_child_edit()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_daily_logs_lock
        BEFORE INSERT OR UPDATE OR DELETE ON daily_logs
        FOR EACH ROW EXECUTE FUNCTION forbid_locked_report_child_edit()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_daily_logs_lock ON daily_logs")
    op.execute("DROP TRIGGER IF EXISTS trg_report_assignments_lock ON report_assignments")
    op.execute("DROP TRIGGER IF EXISTS trg_monthly_reports_owner_immutable ON monthly_reports")
    op.execute("DROP TRIGGER IF EXISTS trg_approval_logs_append_only ON approval_logs")
    op.execute("DROP TRIGGER IF EXISTS trg_audit_trails_append_only ON audit_trails")
    op.execute("DROP FUNCTION IF EXISTS forbid_locked_report_child_edit()")
    op.execute("DROP FUNCTION IF EXISTS forbid_report_owner_change()")
    op.execute("DROP FUNCTION IF EXISTS forbid_row_mutation()")

    for table in (
        "audit_trails",
        "approval_logs",
        "reconciliation_flags",
        "external_excel_records",
        "uploaded_excel_batches",
        "excel_mapping_templates",
        "daily_logs",
        "report_assignments",
        "monthly_reports",
        "reporting_periods",
        "users",
    ):
        op.drop_table(table)

    for name in reversed(list(ENUMS)):
        op.execute(f"DROP TYPE IF EXISTS {name}")
