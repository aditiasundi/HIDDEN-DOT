from datetime import datetime, timedelta

from database import get_db, utcnow
from config import SIMULATION_DATE


def monitor_sla(workflow_id: str) -> dict:
    conn = get_db()
    workflow = conn.execute("SELECT * FROM workflows WHERE id=?", (workflow_id,)).fetchone()
    if not workflow:
        conn.close()
        return {"workflow_id": workflow_id, "error": "Workflow not found"}
    overdue = False
    if workflow["sla_deadline"]:
        try:
            deadline = datetime.fromisoformat(workflow["sla_deadline"].replace("Z", "+00:00"))
            overdue = datetime.fromisoformat(f"{SIMULATION_DATE}T09:00:00+00:00") > deadline
        except Exception:
            overdue = False
    if overdue:
        conn.execute("""INSERT OR IGNORE INTO escalations
            (id,workflow_id,step_id,reason,escalated_to,status,corrective_action,created_at)
            VALUES (?,?,?,?,?,?,?,?)""",
            (f"ESC-{workflow_id}", workflow_id, None, "SLA deadline exceeded",
             workflow["assigned_department"] or "Department Manager",
             "open", "Review blockers and notify approver; consider delegation.", utcnow()))
    conn.commit()
    conn.close()
    return {"workflow_id": workflow_id, "sla_deadline": workflow["sla_deadline"],
            "overdue": overdue, "sla_violation": overdue}
