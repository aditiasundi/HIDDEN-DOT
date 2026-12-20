import json
from pathlib import Path

from database import get_db, utcnow


TOOLS_DIR = Path(__file__).resolve().parent.parent / "data" / "generated"
TOOLS_DIR.mkdir(parents=True, exist_ok=True)


def execute_tool(workflow_id: str, step_id: str, action: str, payload: dict) -> dict:
    conn = get_db()
    idem = f"{workflow_id}:{step_id}:{action}"
    existing = conn.execute(
        "SELECT * FROM execution_logs WHERE idempotency_key=?", (idem,)
    ).fetchone()
    if existing:
        conn.close()
        return json.loads(existing["result"])

    conn.close()
    if action == "reserve_budget":
        result = {"tool": "mock_budget_reservation", "status": "reserved",
                  "reservation_id": f"BR-{step_id[-8:]}", "amount_inr": payload.get("amount")}
    elif action == "request_quotations":
        result = {"tool": "mock_quotation_service", "status": "requested",
                  "quotation_count": 2, "vendors": ["TechOrbit Supplies", "OfficeValue India"]}
    elif action == "generate_purchase_order":
        approvals = payload.get("approval_statuses", [])
        if "pending" in approvals:
            raise PermissionError("Purchase commitment blocked: human approval is still pending")
        po_id = f"PO-{step_id[-8:]}"
        result = {"tool": "mock_purchase_order", "status": "prepared",
                  "purchase_order_id": po_id, "document": str(TOOLS_DIR / f"{po_id}.json")}
        conn = get_db()
        conn.execute("""INSERT INTO purchase_orders
            (id,workflow_id,request_id,vendor,amount_inr,status,approval_id,document_json,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (po_id, workflow_id, payload.get("request_id"), payload.get("vendor"),
             payload.get("amount"), "prepared", payload.get("approval_id"),
             json.dumps(result), utcnow(), utcnow()))
        conn.commit()
        conn.close()
        (TOOLS_DIR / f"{po_id}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    elif action == "confirm_delivery":
        result = {"tool": "mock_delivery_confirmation", "status": "confirmed",
                  "confirmation_id": f"DC-{step_id[-8:]}"}
    elif action == "human_authorisation":
        result = {"tool": "approval_gate", "status": "awaiting_human_authorisation"}
    else:
        result = {"tool": "mock_notification", "status": "completed", "action": action}

    conn = get_db()
    conn.execute("""INSERT INTO execution_logs
        (id,workflow_id,step_id,tool_name,action,status,payload,result,idempotency_key,created_at)
        VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (f"LOG-{step_id[-8:]}", workflow_id, step_id, result["tool"], action, "completed",
         json.dumps(payload), json.dumps(result), idem, utcnow()))
    conn.commit()
    conn.close()
    return result
