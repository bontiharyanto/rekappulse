# RekapPulse

Personnel monthly reports, Excel reconciliation, and multi-stage approval. Milestone 1 covers auth, roles, and the schema. Milestone 2 adds the Excel column mapper and the reconciliation rules.

## Run

```bash
docker compose up --build
```

- Web: http://localhost:3000
- API docs: http://localhost:8000/docs
- Postgres from the host: `localhost:5433` (container port 5432), database `rekappulse`, user and password `rekappulse`

The API container applies Alembic revision `0001_initial` and loads development seed data. Seed does not run when `APP_ENV=production`.

Shared development password: `RekapPulse!2026`

| Role | Email |
| --- | --- |
| Admin | admin@rekappulse.id |
| Reviewer L1 | reviewer@rekappulse.id |
| Project Manager | pm@rekappulse.id |
| Personnel | andi@rekappulse.id |
| Personnel | siti@rekappulse.id |

Seeded period: **10 September - 9 Oktober 2026** (open), with `2026-09-28` as a holiday. Andi Pratama's draft balances to 100 and matches the committed Excel, including WFH on 10 Sep, PDDN on 16 Sep, leave on 18 Sep, and verified overtime on 21 Sep. Siti Rahma's draft is the exception set: weights total 90, plus attendance, leave, overtime, and PDDN mismatches. Re-running `python -m app.seed` fills anything missing and refreshes flags. Change `JWT_SECRET` before any shared deployment.

## Checks

```bash
cd backend && python -m pip install -r requirements-dev.txt && pytest
```

## Access

- `PERSONNEL` sees only their own reports.
- `ADMIN` manages users and reporting periods.
- `REVIEWER_L1` and `PROJECT_MANAGER` can read users and every report in this tenant.
- `audit_trails` and `approval_logs` reject updates and deletes.
- Assignment rows and daily logs reject writes while the parent report is not `DRAFT` or `NEED_REVISION`.

## Excel and reconciliation

Admins open **Impor Excel**, choose the header row, map columns, preview validation badges, and commit. Committed rows feed `ReconciliationService`.

Rules: `ATTENDANCE_MISMATCH` (status or clocks over 15 minutes), `LEAVE_CONFLICT` (critical), `OVERTIME_UNVERIFIED`, `PDDN_MISMATCH`, and `WEIGHT_SUM_INVALID` (blocks submit unless weights sum to 100).

## Next

Milestone 3 is the personnel report editor. Milestone 4 is approval, audit, PDF, and the team workbook.
