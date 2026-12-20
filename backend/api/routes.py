import json
import uuid
from datetime import datetime
from flask import Blueprint, current_app, jsonify, request

from database import get_db, utcnow
from engines.extraction import extract_request
from policy.engine import evaluate_request
from engines.workflow import generate_workflow
from execution.engine import execute_workflow
from services.sla import monitor_sla
from analytics.process_mining import process_mining_summary, analyze_bottlenecks, generate_improvements


api = Blueprint("api", __name__, url_prefix="/api")


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def identity():
    return {
        "name": request.headers.get("X-User-Name", "System"),
        "role": request.headers.get("X-User-Role", "admin"),
    }


def row_dict(row):
    return dict(row) if row else None


def audit(conn, workflow_id, request_id, action, details):
    actor = identity()
    conn.execute("""INSERT INTO audit_events
        (id,workflow_id,request_id,actor,action,details,timestamp)
        VALUES (?,?,?,?,?,?,?)""",
        (new_id("AUD"), workflow_id, request_id, actor["name"], action,
         json.dumps(details, sort_keys=True), utcnow()))


@api.get("/health")
def health():
    return jsonify({"status": "ok", "service": "Hidden Dot Autonomous Workflow Backend",
                    "simulation_date": "2026-12-05",
                    "read_only": current_app.config.get("PUBLIC_READ_ONLY", False)})


@api.get("/dashboard/summary")
def dashboard():
    conn = get_db()
    summary = {
        "requests": conn.execute("SELECT COUNT(*) c FROM requests").fetchone()["c"],
        "workflows": conn.execute("SELECT COUNT(*) c FROM workflows").fetchone()["c"],
        "pending_approvals": conn.execute("SELECT COUNT(*) c FROM approvals WHERE status='pending'").fetchone()["c"],
        "completed_workflows": conn.execute("SELECT COUNT(*) c FROM workflows WHERE status='completed'").fetchone()["c"],
        "overdue_workflows": conn.execute("SELECT COUNT(*) c FROM escalations WHERE status='open'").fetchone()["c"],
    }
    conn.close()
    return jsonify(summary)


def create_request(payload: dict, source: str):
    text = (payload.get("text") or payload.get("raw_text") or "").strip()
    if len(text) < 3:
        return None, ("text/raw_text is required", 400)
    requester = payload.get("requester", "")
    department = payload.get("department", "")
    extracted = extract_request(text, requester, department,
                                use_ollama=bool(payload.get("use_ollama", False)))
    request_id = payload.get("id") or new_id("REQ")
    now = utcnow()
    conn = get_db()
    try:
        existing = conn.execute("SELECT id FROM requests WHERE id=?", (request_id,)).fetchone()
        if existing:
            conn.close()
            return None, ("Duplicate request id", 409)
        status = "awaiting_information" if extracted["missing_information"] else "received"
        conn.execute("""INSERT INTO requests
            (id,title,raw_text,requester,department,request_type,status,source,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (request_id, extracted["title"], text, requester or None, department or extracted["department"],
             extracted["request_type"], status, source, now, now))
        conn.execute("""INSERT INTO request_extractions
            (id,request_id,extracted_json,missing_json,confidence,explanation,provider,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?)""",
            (new_id("EXT"), request_id, json.dumps(extracted), json.dumps(extracted["missing_information"]),
             extracted["confidence"], "Deterministic or optional Ollama extraction with missing values flagged.",
             extracted["_provider"], now, now))
        audit(conn, None, request_id, "request_received",
              {"source": source, "missing_fields": extracted["missing_information"]})
        conn.commit()
    finally:
        conn.close()
    return {"id": request_id, "status": status, "extraction": extracted}, None


@api.post("/requests")
def post_request():
    payload = request.get_json(silent=True) or {}
    result, error = create_request(payload, "api")
    if error:
        return jsonify({"error": error[0]}), error[1]
    return jsonify(result), 201


@api.post("/requests/email")
def post_email():
    payload = request.get_json(silent=True) or {}
    payload.setdefault("text", payload.get("subject", "") + "\n" + payload.get("body", ""))
    result, error = create_request(payload, "email")
    if error:
        return jsonify({"error": error[0]}), error[1]
    return jsonify(result), 201


@api.post("/requests/bulk-import")
def bulk_import():
    payload = request.get_json(silent=True) or []
    if not isinstance(payload, list):
        return jsonify({"error": "JSON array required"}), 400
    created, errors = [], []
    for item in payload:
        result, error = create_request(item, "bulk")
        if error:
            errors.append({"item": item, "error": error[0]})
        else:
            created.append(result)
    return jsonify({"created": created, "errors": errors, "count": len(created)}), 207


@api.get("/requests")
def list_requests():
    conn = get_db()
    rows = conn.execute("SELECT * FROM requests ORDER BY created_at DESC").fetchall()
    conn.close()
    return jsonify([row_dict(r) for r in rows])


@api.get("/requests/<request_id>")
def get_request(request_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM requests WHERE id=?", (request_id,)).fetchone()
    extraction = conn.execute("SELECT * FROM request_extractions WHERE request_id=?", (request_id,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Request not found"}), 404
    result = row_dict(row)
    if extraction:
        result["extraction"] = json.loads(extraction["extracted_json"])
    return jsonify(result)


@api.post("/requests/<request_id>/analyse")
def analyse_request(request_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM request_extractions WHERE request_id=?", (request_id,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Request extraction not found"}), 404
    extraction = json.loads(row["extracted_json"])
    return jsonify({"request_id": request_id, "extraction": extraction,
                    "missing_information": extraction.get("missing_information", [])})


@api.post("/requests/<request_id>/validate")
def validate_request(request_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM request_extractions WHERE request_id=?", (request_id,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Request extraction not found"}), 404
    extraction = json.loads(row["extracted_json"])
    evaluations = evaluate_request(request_id, extraction)
    conn = get_db()
    now = utcnow()
    for ev in evaluations:
        conn.execute("""INSERT INTO policy_evaluations
            (id,request_id,policy_id,rule,status,observed_json,expected_json,explanation,
             corrective_action,created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (new_id("EV"), request_id, ev["policy_id"], ev["rule"], ev["status"],
             json.dumps(ev["observed"]), json.dumps(ev["expected_condition"]),
             ev["explanation"], ev["required_corrective_action"], now))
    audit(conn, None, request_id, "policy_validation", {"result_count": len(evaluations)})
    conn.commit()
    conn.close()
    return jsonify({"request_id": request_id, "evaluations": evaluations})


@api.post("/requests/<request_id>/generate-workflow")
def create_workflow(request_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM request_extractions WHERE request_id=?", (request_id,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Request extraction not found"}), 404
    extraction = json.loads(row["extracted_json"])
    workflow = generate_workflow(request_id, extraction)
    return jsonify(workflow), 201


@api.get("/workflows")
def list_workflows():
    conn = get_db()
    rows = conn.execute("SELECT * FROM workflows ORDER BY created_at DESC").fetchall()
    result = []
    for row in rows:
        item = row_dict(row)
        steps = conn.execute("SELECT * FROM workflow_steps WHERE workflow_id=? ORDER BY created_at",
                             (row["id"],)).fetchall()
        item["steps"] = [row_dict(s) for s in steps]
        result.append(item)
    conn.close()
    return jsonify(result)


@api.get("/workflows/<workflow_id>")
def get_workflow(workflow_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM workflows WHERE id=?", (workflow_id,)).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "Workflow not found"}), 404
    steps = conn.execute("SELECT * FROM workflow_steps WHERE workflow_id=? ORDER BY created_at",
                         (workflow_id,)).fetchall()
    approvals = conn.execute("SELECT * FROM approvals WHERE workflow_id=?", (workflow_id,)).fetchall()
    logs = conn.execute("SELECT * FROM execution_logs WHERE workflow_id=? ORDER BY created_at",
                        (workflow_id,)).fetchall()
    conn.close()
    result = row_dict(row)
    result["steps"] = [row_dict(s) for s in steps]
    result["approvals"] = [row_dict(a) for a in approvals]
    result["execution_logs"] = [row_dict(l) for l in logs]
    return jsonify(result)


@api.post("/workflows/<workflow_id>/execute")
def execute(workflow_id):
    try:
        return jsonify(execute_workflow(workflow_id))
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404


@api.post("/workflows/<workflow_id>/simulate")
def simulate(workflow_id):
    payload = request.get_json(silent=True) or {}
    conn = get_db()
    row = conn.execute("SELECT * FROM workflows WHERE id=?", (workflow_id,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Workflow not found"}), 404
    if payload.get("overdue"):
        monitor_sla(workflow_id)
    result = execute_workflow(workflow_id, simulate=True)
    return jsonify(result)


@api.get("/approvals/pending")
def pending_approvals():
    conn = get_db()
    rows = conn.execute("SELECT * FROM approvals WHERE status='pending' ORDER BY created_at").fetchall()
    conn.close()
    return jsonify([row_dict(r) for r in rows])


def decide_approval(approval_id, decision):
    payload = request.get_json(silent=True) or {}
    comments = (payload.get("comments") or "").strip()
    if not comments:
        return jsonify({"error": "Approval comments are required"}), 400
    actor = identity()
    conn = get_db()
    approval = conn.execute("SELECT * FROM approvals WHERE id=?", (approval_id,)).fetchone()
    if not approval:
        conn.close()
        return jsonify({"error": "Approval not found"}), 404
    approver = conn.execute("SELECT * FROM employees WHERE id=?", (approval["approver_id"],)).fetchone()
    if not approver:
        conn.close()
        return jsonify({"error": "Assigned approver does not exist"}), 409
    supplied_name = actor["name"]
    if supplied_name != "System" and supplied_name != approver["name"]:
        conn.close()
        return jsonify({"error": "Authenticated identity does not match assigned approver"}), 403
    if actor["role"] not in (approver["role"], "admin", "finance", "department_manager", "director"):
        conn.close()
        return jsonify({"error": "Identity role is not authorised"}), 403
    conn.execute("""UPDATE approvals SET status=?, comments=?, timestamp=?, updated_at=? WHERE id=?""",
                 (decision, comments, utcnow(), utcnow(), approval_id))
    audit(conn, approval["workflow_id"], approval["request_id"], f"approval_{decision}",
          {"actor": supplied_name, "comments": comments})
    if decision == "rejected":
        conn.execute("UPDATE workflows SET status='rejected', updated_at=? WHERE id=?",
                     (utcnow(), approval["workflow_id"]))
    elif decision == "changes_requested":
        conn.execute("UPDATE workflows SET status='awaiting_changes', updated_at=? WHERE id=?",
                     (utcnow(), approval["workflow_id"]))
    conn.commit()
    conn.close()
    return jsonify({"approval_id": approval_id, "status": decision,
                    "comments": comments, "timestamp": utcnow()})


@api.post("/approvals/<approval_id>/approve")
def approve(approval_id):
    return decide_approval(approval_id, "approved")


@api.post("/approvals/<approval_id>/reject")
def reject(approval_id):
    return decide_approval(approval_id, "rejected")


@api.post("/approvals/<approval_id>/request-changes")
def changes(approval_id):
    return decide_approval(approval_id, "changes_requested")


@api.get("/policies")
def policies():
    conn = get_db()
    rows = conn.execute("SELECT id,title,text,source_file,active FROM policies ORDER BY id").fetchall()
    conn.close()
    return jsonify([row_dict(r) for r in rows])


@api.get("/policies/<policy_id>")
def policy(policy_id):
    conn = get_db()
    row = conn.execute("SELECT id,title,text,source_file,active FROM policies WHERE id=?",
                       (policy_id.upper(),)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Policy not found"}), 404
    return jsonify(row_dict(row))


@api.get("/audit/<workflow_id>")
def audit_events(workflow_id):
    conn = get_db()
    rows = conn.execute("SELECT * FROM audit_events WHERE workflow_id=? ORDER BY timestamp",
                        (workflow_id,)).fetchall()
    conn.close()
    return jsonify([row_dict(r) for r in rows])


@api.get("/analytics/process-mining")
def analytics_process_mining():
    return jsonify(process_mining_summary())


@api.get("/analytics/bottlenecks")
def analytics_bottlenecks():
    return jsonify({"bottlenecks": analyze_bottlenecks()})


@api.get("/analytics/improvements")
def analytics_improvements():
    return jsonify({"recommendations": generate_improvements()})


@api.get("/analytics/department-performance")
def department_performance():
    return jsonify(process_mining_summary()["departments"])


@api.get("/analytics/sla")
def analytics_sla():
    conn = get_db()
    rows = conn.execute("SELECT id,sla_deadline,status FROM workflows").fetchall()
    escalations = conn.execute("SELECT COUNT(*) c FROM escalations WHERE status='open'").fetchone()["c"]
    conn.close()
    return jsonify({"workflows": [row_dict(r) for r in rows],
                    "open_escalations": escalations,
                    "configured_standard_sla_hours": 48})


@api.get("/employees")
def employees():
    conn = get_db()
    rows = conn.execute("SELECT * FROM employees ORDER BY department,name").fetchall()
    conn.close()
    return jsonify([row_dict(r) for r in rows])


@api.get("/vendors")
def vendors():
    conn = get_db()
    rows = conn.execute("SELECT * FROM vendors ORDER BY name").fetchall()
    conn.close()
    return jsonify([row_dict(r) for r in rows])


@api.get("/budgets")
def budgets():
    conn = get_db()
    rows = conn.execute("SELECT * FROM budgets ORDER BY department").fetchall()
    conn.close()
    return jsonify([row_dict(r) for r in rows])
