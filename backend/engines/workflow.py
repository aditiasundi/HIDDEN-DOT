import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List

from config import SLA_HOURS, SIMULATION_DATE
from database import get_db, utcnow


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def add_audit(conn, workflow_id: str, request_id: str, actor: str, action: str, details: Dict):
    import json
    conn.execute("""INSERT INTO audit_events
        (id,workflow_id,request_id,actor,action,details,timestamp)
        VALUES (?,?,?,?,?,?,?)""",
        (new_id("AUD"), workflow_id, request_id, actor, action, json.dumps(details, sort_keys=True), utcnow()))


def find_approver(conn, role: str, requester: str = "") -> Dict:
    candidates = conn.execute(
        "SELECT * FROM employees WHERE role=? AND on_leave=0 AND available=1", (role,)
    ).fetchall()
    for row in candidates:
        if row["name"] != requester:
            return dict(row)
    delegates = conn.execute(
        "SELECT * FROM employees WHERE role=? AND on_leave=0 AND available=1",
        ("finance_delegate" if role == "finance" else "director",)
    ).fetchall()
    for row in delegates:
        if row["name"] != requester:
            return dict(row)
    return {}


def generate_workflow(request_id: str, extraction: Dict) -> Dict:
    conn = get_db()
    request = conn.execute("SELECT * FROM requests WHERE id=?", (request_id,)).fetchone()
    if not request:
        conn.close()
        raise LookupError("Request not found")
    department = extraction.get("department") or request["department"] or "Operations"
    amount = extraction.get("estimated_inr")
    requester = extraction.get("requester") or request["requester"] or ""
    now = utcnow()
    simulated_now = datetime.fromisoformat(f"{SIMULATION_DATE}T09:00:00+00:00")
    deadline = (simulated_now + timedelta(hours=SLA_HOURS)).isoformat()
    workflow_id = new_id("WF")

    conn.execute("""INSERT INTO workflows
        (id,request_id,category,priority,status,assigned_department,assigned_employee,
         approver_id,policy_references,sla_deadline,escalation_route,started_at,completed_at,created_at,updated_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (workflow_id, request_id, extraction.get("request_type", "procurement"),
         extraction.get("urgency", "normal"), "awaiting_information"
         if extraction.get("missing_information") else "planned",
         department, None, None, "P01,P02,P03,P04,P05,P06,P07,P08,P09,P10",
         deadline, "Department Manager -> Finance -> Director", now, None, now, now))

    finance = find_approver(conn, "finance", requester)
    director = find_approver(conn, "director", requester)
    department_manager = conn.execute(
        "SELECT * FROM employees WHERE department=? AND role='department_manager' LIMIT 1",
        (department,)
    ).fetchone()
    manager = dict(department_manager) if department_manager else {}
    if not manager:
        manager = find_approver(conn, "department_manager", requester)

    original_approver = manager
    delegate_reason = None
    if original_approver and original_approver.get("on_leave"):
        delegate = find_approver(conn, "department_manager", requester)
        if delegate:
            delegate_reason = "Original departmental manager is on leave; delegated to eligible manager."
            conn.execute("""INSERT INTO delegations
                (id,workflow_id,original_approver_id,delegate_id,reason,status,created_at)
                VALUES (?,?,?,?,?,?,?)""",
                (new_id("DEL"), workflow_id, original_approver["id"], delegate["id"],
                 delegate_reason, "active", now))
            original_approver = delegate

    steps: List[Dict] = []

    def add_step(name, step_type, department_name, employee_id=None, approver_id=None,
                 action=None, expected=None):
        step_id = new_id("STEP")
        conn.execute("""INSERT INTO workflow_steps
            (id,workflow_id,name,step_type,status,responsible_department,assigned_employee,
             approver_id,execution_action,expected_output,retry_count,max_retries,due_at,
             started_at,completed_at,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (step_id, workflow_id, name, step_type, "pending", department_name,
             employee_id, approver_id, action, expected, 0, 3, deadline,
             None, None, now, now))
        steps.append({"id": step_id, "name": name, "step_type": step_type})
        return step_id

    requester_step = add_step("Capture and validate request", "validate", department)
    quotation_step = None
    if amount is not None and amount > 100000:
        quotation_step = add_step("Collect at least two quotations", "quotation",
                                  "Procurement", action="request_quotations",
                                  expected="Two quotation records")
        conn.execute("INSERT INTO workflow_dependencies (id,workflow_id,step_id,depends_on_step_id) VALUES (?,?,?,?)",
                     (new_id("DEP"), workflow_id, quotation_step, requester_step))

    budget_step = add_step("Reserve department budget", "budget", "Finance",
                           finance.get("id"), action="reserve_budget",
                           expected="Budget reservation record")
    approval_step = add_step("Human departmental and Finance approval", "approval",
                             "Finance", finance.get("id"),
                             approver_id=finance.get("id"),
                             action="human_authorisation",
                             expected="Approved status")
    conn.execute("INSERT INTO workflow_dependencies (id,workflow_id,step_id,depends_on_step_id) VALUES (?,?,?,?)",
                 (new_id("DEP"), workflow_id, budget_step,
                  quotation_step if quotation_step else requester_step))
    conn.execute("INSERT INTO workflow_dependencies (id,workflow_id,step_id,depends_on_step_id) VALUES (?,?,?,?)",
                 (new_id("DEP"), workflow_id, approval_step, budget_step))

    if amount is not None and amount > 500000:
        director_step = add_step("Director approval", "approval", "Director Office",
                                 director.get("id"), approver_id=director.get("id"),
                                 action="human_authorisation", expected="Director approved")
        conn.execute("INSERT INTO workflow_dependencies (id,workflow_id,step_id,depends_on_step_id) VALUES (?,?,?,?)",
                     (new_id("DEP"), workflow_id, director_step, approval_step))
        purchase_prerequisite = director_step
    else:
        purchase_prerequisite = approval_step

    po_step = add_step("Prepare and issue approved purchase order", "procurement",
                       "Procurement", action="generate_purchase_order",
                       expected="Purchase order document")
    conn.execute("INSERT INTO workflow_dependencies (id,workflow_id,step_id,depends_on_step_id) VALUES (?,?,?,?)",
                 (new_id("DEP"), workflow_id, po_step, purchase_prerequisite))
    delivery_step = add_step("Confirm mock delivery", "delivery", "Procurement",
                             action="confirm_delivery", expected="Delivery confirmation")
    conn.execute("INSERT INTO workflow_dependencies (id,workflow_id,step_id,depends_on_step_id) VALUES (?,?,?,?)",
                 (new_id("DEP"), workflow_id, delivery_step, po_step))

    assigned_employee = manager.get("id") if manager else None
    approver_id = finance.get("id")
    conn.execute("""UPDATE workflows SET assigned_employee=?, approver_id=?, status=?,
        updated_at=? WHERE id=?""",
        (assigned_employee, approver_id,
         "awaiting_information" if extraction.get("missing_information") else "planned",
         now, workflow_id))

    if finance:
        conn.execute("""INSERT INTO approvals
            (id,workflow_id,request_id,approver_id,original_approver_id,required_role,status,
             comments,timestamp,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (new_id("APR"), workflow_id, request_id, finance["id"], finance["id"], "finance",
             "pending", None, None, now, now))
    if amount is not None and amount > 500000 and director:
        conn.execute("""INSERT INTO approvals
            (id,workflow_id,request_id,approver_id,original_approver_id,required_role,status,
             comments,timestamp,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (new_id("APR"), workflow_id, request_id, director["id"], director["id"], "director",
             "pending", None, None, now, now))

    conn.execute("UPDATE requests SET status=?, updated_at=? WHERE id=?", ("workflow_created", now, request_id))
    add_audit(conn, workflow_id, request_id, requester or "system", "workflow_generated",
              {"department": department, "steps": len(steps), "delegated": bool(delegate_reason)})
    conn.commit()
    row = conn.execute("SELECT * FROM workflows WHERE id=?", (workflow_id,)).fetchone()
    conn.close()
    return dict(row)
