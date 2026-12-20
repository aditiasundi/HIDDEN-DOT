import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Optional

from config import DATABASE_PATH, SIMULATION_DATE


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS employees (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, department TEXT NOT NULL, role TEXT NOT NULL,
 manager_id TEXT, on_leave INTEGER DEFAULT 0, available INTEGER DEFAULT 1,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS departments (
 id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, manager_id TEXT, budget_inr REAL DEFAULT 0,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS budgets (
 id TEXT PRIMARY KEY, department TEXT NOT NULL, period TEXT NOT NULL,
 allocated_inr REAL NOT NULL, spent_inr REAL DEFAULT 0, available_inr REAL NOT NULL,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS vendors (
 id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, status TEXT NOT NULL,
 approved INTEGER DEFAULT 0, category TEXT, risk_rating TEXT,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS policies (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, text TEXT NOT NULL,
 source_file TEXT, active INTEGER DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS requests (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, raw_text TEXT NOT NULL, requester TEXT,
 department TEXT, request_type TEXT, status TEXT NOT NULL,
 source TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS request_extractions (
 id TEXT PRIMARY KEY, request_id TEXT UNIQUE NOT NULL,
 extracted_json TEXT NOT NULL, missing_json TEXT NOT NULL, confidence REAL,
 explanation TEXT, provider TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 FOREIGN KEY(request_id) REFERENCES requests(id)
);
CREATE TABLE IF NOT EXISTS policy_evaluations (
 id TEXT PRIMARY KEY, request_id TEXT NOT NULL, policy_id TEXT,
 rule TEXT NOT NULL, status TEXT NOT NULL, observed_json TEXT,
 expected_json TEXT, explanation TEXT, corrective_action TEXT,
 created_at TEXT NOT NULL,
 FOREIGN KEY(request_id) REFERENCES requests(id)
);
CREATE TABLE IF NOT EXISTS workflows (
 id TEXT PRIMARY KEY, request_id TEXT NOT NULL, category TEXT, priority TEXT,
 status TEXT NOT NULL, assigned_department TEXT, assigned_employee TEXT,
 approver_id TEXT, policy_references TEXT, sla_deadline TEXT,
 escalation_route TEXT, started_at TEXT, completed_at TEXT,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 FOREIGN KEY(request_id) REFERENCES requests(id)
);
CREATE TABLE IF NOT EXISTS workflow_steps (
 id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL, name TEXT NOT NULL,
 step_type TEXT NOT NULL, status TEXT NOT NULL, responsible_department TEXT,
 assigned_employee TEXT, approver_id TEXT, execution_action TEXT,
 expected_output TEXT, retry_count INTEGER DEFAULT 0, max_retries INTEGER DEFAULT 3,
 due_at TEXT, started_at TEXT, completed_at TEXT,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 FOREIGN KEY(workflow_id) REFERENCES workflows(id)
);
CREATE TABLE IF NOT EXISTS workflow_dependencies (
 id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL, step_id TEXT NOT NULL,
 depends_on_step_id TEXT NOT NULL,
 FOREIGN KEY(workflow_id) REFERENCES workflows(id),
 FOREIGN KEY(step_id) REFERENCES workflow_steps(id),
 FOREIGN KEY(depends_on_step_id) REFERENCES workflow_steps(id)
);
CREATE TABLE IF NOT EXISTS approvals (
 id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL, request_id TEXT NOT NULL,
 approver_id TEXT NOT NULL, original_approver_id TEXT, required_role TEXT,
 status TEXT NOT NULL, comments TEXT, timestamp TEXT,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 FOREIGN KEY(workflow_id) REFERENCES workflows(id)
);
CREATE TABLE IF NOT EXISTS delegations (
 id TEXT PRIMARY KEY, workflow_id TEXT, original_approver_id TEXT NOT NULL,
 delegate_id TEXT NOT NULL, reason TEXT NOT NULL, status TEXT DEFAULT 'active',
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS execution_logs (
 id TEXT PRIMARY KEY, workflow_id TEXT, step_id TEXT, tool_name TEXT,
 action TEXT, status TEXT, payload TEXT, result TEXT, idempotency_key TEXT,
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notifications (
 id TEXT PRIMARY KEY, recipient TEXT, channel TEXT, subject TEXT,
 message TEXT, status TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS purchase_orders (
 id TEXT PRIMARY KEY, workflow_id TEXT, request_id TEXT, vendor TEXT,
 amount_inr REAL, status TEXT, approval_id TEXT, document_json TEXT,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS escalations (
 id TEXT PRIMARY KEY, workflow_id TEXT, step_id TEXT, reason TEXT,
 escalated_to TEXT, status TEXT, corrective_action TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS historical_cases (
 id TEXT PRIMARY KEY, workflow_id TEXT, department TEXT, step_type TEXT,
 request_category TEXT, ready_at TEXT, started_at TEXT, finished_at TEXT,
 sla_hours REAL, sla_met INTEGER, rework INTEGER, status TEXT
);
CREATE TABLE IF NOT EXISTS bottleneck_analysis (
 id TEXT PRIMARY KEY, department TEXT, stage TEXT, avg_wait_hours REAL,
 avg_processing_hours REAL, violation_rate REAL, severity TEXT,
 case_count INTEGER, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS improvement_recommendations (
 id TEXT PRIMARY KEY, bottleneck TEXT, evidence TEXT, department TEXT,
 stage TEXT, root_cause TEXT, proposal TEXT, expected_impact TEXT,
 confidence REAL, case_count INTEGER, status TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_events (
 id TEXT PRIMARY KEY, workflow_id TEXT, request_id TEXT, actor TEXT,
 action TEXT, details TEXT, timestamp TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_requests_status ON requests(status);
CREATE INDEX IF NOT EXISTS idx_workflows_status ON workflows(status);
CREATE INDEX IF NOT EXISTS idx_steps_status ON workflow_steps(status);
CREATE INDEX IF NOT EXISTS idx_approvals_status ON approvals(status);
CREATE INDEX IF NOT EXISTS idx_audit_workflow ON audit_events(workflow_id);
"""


def utcnow() -> str:
    # Shared simulated company clock; no real-world or future dates in workflow records.
    return f"{SIMULATION_DATE}T09:00:00+00:00"


def get_db() -> sqlite3.Connection:
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


def init_db() -> None:
    conn = get_db()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
