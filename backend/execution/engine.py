from datetime import datetime, timezone
import json
from typing import Dict, List

from database import get_db, utcnow
from tools.mock_tools import execute_tool
from engines.workflow import add_audit


def is_step_ready(conn, workflow_id: str, step_id: str) -> bool:
    deps = conn.execute(
        "SELECT depends_on_step_id FROM workflow_dependencies WHERE workflow_id=? AND step_id=?",
        (workflow_id, step_id),
    ).fetchall()
    if not deps:
        return True
    for dep in deps:
        row = conn.execute("SELECT status FROM workflow_steps WHERE id=?", (dep["depends_on_step_id"],)).fetchone()
        if not row or row["status"] != "completed":
            return False
    return True


def execute_workflow(workflow_id: str, simulate: bool = False) -> Dict:
    conn = get_db()
    workflow = conn.execute("SELECT * FROM workflows WHERE id=?", (workflow_id,)).fetchone()
    if not workflow:
        conn.close()
        raise LookupError("Workflow not found")
    if workflow["status"] in ("completed", "cancelled", "rejected"):
        conn.close()
        return {"workflow_id": workflow_id, "status": workflow["status"],
                "message": "Terminal workflow state; no duplicate execution"}

    request = conn.execute("SELECT * FROM requests WHERE id=?", (workflow["request_id"],)).fetchone()
    extraction_row = conn.execute(
        "SELECT extracted_json FROM request_extractions WHERE request_id=?",
        (workflow["request_id"],),
    ).fetchone()
    extraction = json.loads(extraction_row["extracted_json"]) if extraction_row else {}

    if workflow["status"] == "awaiting_information":
        conn.close()
        return {"workflow_id": workflow_id, "status": workflow["status"],
                "message": "Clarification is required before execution"}

    steps = conn.execute(
        "SELECT * FROM workflow_steps WHERE workflow_id=? ORDER BY created_at",
        (workflow_id,),
    ).fetchall()
    progressed = []
    for step in steps:
        if step["status"] in ("completed", "blocked", "cancelled"):
            continue
        if not is_step_ready(conn, workflow_id, step["id"]):
            continue

        if step["step_type"] == "approval":
            pending = conn.execute(
                "SELECT id,status FROM approvals WHERE workflow_id=? AND status='pending'",
                (workflow_id,),
            ).fetchall()
            if pending:
                conn.execute("UPDATE workflow_steps SET status='waiting_approval', updated_at=? WHERE id=?",
                             (utcnow(), step["id"]))
                progressed.append({"step_id": step["id"], "status": "waiting_approval"})
                continue

        if step["execution_action"] == "generate_purchase_order":
            pending = conn.execute(
                "SELECT id FROM approvals WHERE workflow_id=? AND status!='approved'",
                (workflow_id,),
            ).fetchall()
            if pending:
                conn.execute("UPDATE workflow_steps SET status='blocked', updated_at=? WHERE id=?",
                             (utcnow(), step["id"]))
                progressed.append({"step_id": step["id"], "status": "blocked",
                                   "reason": "Pending human approval"})
                continue

        conn.execute("UPDATE workflow_steps SET status='running', started_at=COALESCE(started_at,?), updated_at=? WHERE id=?",
                     (utcnow(), utcnow(), step["id"]))
        conn.commit()
        conn.close()
        try:
            result = execute_tool(workflow_id, step["id"], step["execution_action"] or "notify",
                                  {"amount": extraction.get("estimated_inr"),
                                   "vendor": extraction.get("vendor"),
                                   "request_id": workflow["request_id"],
                                   "approval_statuses": ["approved"]})
        except PermissionError as exc:
            conn = get_db()
            conn.execute("UPDATE workflow_steps SET status='blocked', updated_at=? WHERE id=?",
                         (utcnow(), step["id"]))
            conn.commit()
            conn.close()
            return {"workflow_id": workflow_id, "status": "blocked",
                    "message": str(exc), "progressed": progressed}

        conn = get_db()
        now = utcnow()
        conn.execute("UPDATE workflow_steps SET status='completed', completed_at=?, updated_at=? WHERE id=?",
                     (now, now, step["id"]))
        add_audit(conn, workflow_id, workflow["request_id"], "workflow_engine",
                  "step_completed", {"step_id": step["id"], "result": result})
        conn.commit()
        progressed.append({"step_id": step["id"], "status": "completed", "result": result})

    remaining = conn.execute(
        "SELECT COUNT(*) AS c FROM workflow_steps WHERE workflow_id=? AND status!='completed'",
        (workflow_id,),
    ).fetchone()["c"]
    pending_approvals = conn.execute(
        "SELECT COUNT(*) AS c FROM approvals WHERE workflow_id=? AND status!='approved'",
        (workflow_id,),
    ).fetchone()["c"]
    if remaining == 0 and pending_approvals == 0:
        now = utcnow()
        conn.execute("UPDATE workflows SET status='completed', completed_at=?, updated_at=? WHERE id=?",
                     (now, now, workflow_id))
        conn.execute("UPDATE requests SET status='completed', updated_at=? WHERE id=?",
                     (now, workflow["request_id"]))
        add_audit(conn, workflow_id, workflow["request_id"], "workflow_engine",
                  "workflow_completed", {"verified": True})
        final_status = "completed"
    else:
        conn.execute("UPDATE workflows SET status='in_progress', updated_at=? WHERE id=?",
                     (utcnow(), workflow_id))
        final_status = "in_progress"
    conn.commit()
    conn.close()
    return {"workflow_id": workflow_id, "status": final_status,
            "progressed": progressed, "remaining_steps": remaining,
            "pending_approvals": pending_approvals}
