import json
import os
import tempfile
import gc

import pytest

import config
from database import init_db, get_db
from app import app
from engines.extraction import deterministic_extract
from policy.engine import evaluate_request
from engines.workflow import generate_workflow
from data.seed_data import ensure_fallback_data
from services.data_loader import seed_database


@pytest.fixture(autouse=True)
def isolated_db(monkeypatch):
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    monkeypatch.setattr(config, "DATABASE_PATH", path)
    monkeypatch.setattr("database.DATABASE_PATH", path)
    monkeypatch.setitem(app.config, "PUBLIC_READ_ONLY", False)
    init_db()
    ensure_fallback_data()
    seed_database()
    yield
    gc.collect()
    try:
        os.unlink(path)
    except (FileNotFoundError, PermissionError):
        pass


@pytest.fixture
def client():
    return app.test_client()


def submit(client, text="We need 15 laptops for IT & AI. Estimated cost is Rs. 9,00,000.",
           requester="Tara Joshi", department="IT & AI"):
    response = client.post("/api/requests", json={"text": text, "requester": requester,
                                                  "department": department})
    assert response.status_code == 201
    return response.get_json()


def test_extraction_and_missing_fields():
    extracted = deterministic_extract("We need laptops", requester="")
    assert extracted["item_or_service"] == "laptop"
    assert "estimated_inr" in extracted["missing_information"]
    assert extracted["_provider"] == "deterministic"


def test_flask_serves_frontend_and_api_on_same_origin(client):
    page = client.get("/")
    assert page.status_code == 200
    assert b"Hidden Dot AI" in page.data
    assert client.get("/api/health").status_code == 200


def test_public_read_only_mode_blocks_mutations(client, monkeypatch):
    monkeypatch.setitem(app.config, "PUBLIC_READ_ONLY", True)
    response = client.post("/api/requests", json={"text": "Test procurement request"})
    assert response.status_code == 403
    assert response.get_json()["error"] == "This public demo is read-only."
    assert client.get("/api/health").get_json()["read_only"] is True


def test_budget_enforcement():
    extracted = deterministic_extract("15 laptops cost Rs. 9,00,000",
                                      requester="Tara Joshi", department_hint="IT & AI")
    conn = get_db()
    conn.execute("""INSERT OR REPLACE INTO requests
        (id,title,raw_text,requester,department,request_type,status,source,created_at,updated_at)
        VALUES (?,?,?,?,?,?,?,?,?,?)""",
        ("T1", "Test", "test", "Tara Joshi", "IT & AI", "procurement", "received", "test",
         "2026-12-05", "2026-12-05"))
    conn.execute("""UPDATE budgets SET allocated_inr=?, spent_inr=?, available_inr=? WHERE department=?""",
                  (1000000, 500000, 500000, "IT & AI"))
    conn.commit()
    conn.close()
    results = evaluate_request("T1", extracted)
    budget = next(r for r in results if r["policy_id"] == "P04")
    assert budget["status"] == "failed"


def test_blacklisted_vendor_cannot_be_used(client):
    conn = get_db()
    conn.execute("""INSERT OR REPLACE INTO vendors (id,name,status,approved,category,risk_rating,created_at,updated_at)
        VALUES (?,?,?,?,?,?,?,?)""",
        ("V999", "Unverified Systems", "blacklisted", 0, "IT", "high", "2026-12-05", "2026-12-05"))
    conn.commit()
    conn.close()
    submitted = submit(client)
    # Vendor is checked in the policy evaluator rather than silently accepted.
    conn = get_db()
    conn.execute("""INSERT OR REPLACE INTO request_extractions
        (id,request_id,extracted_json,missing_json,confidence,explanation,provider,created_at,updated_at)
        VALUES (?,?,?,?,?,?,?,?,?)""",
        ("EXT1", submitted["id"], json.dumps({"department": "IT & AI", "estimated_inr": 900000,
                                             "vendor": "Unverified Systems", "requester": "Tara Joshi",
                                             "quantity": 15}),
         "[]", 0.9, "test", "deterministic", "2026-12-05", "2026-12-05"))
    conn.commit()
    conn.close()
    response = client.post(f"/api/requests/{submitted['id']}/validate")
    assert response.status_code == 200
    evaluation = next(r for r in response.get_json()["evaluations"] if r["policy_id"] == "P05")
    assert evaluation["status"] == "failed"


def test_unapproved_financial_request_cannot_issue_purchase(client):
    submitted = submit(client)
    rid = submitted["id"]
    client.post(f"/api/requests/{rid}/validate")
    generated = client.post(f"/api/requests/{rid}/generate-workflow")
    assert generated.status_code == 201
    wid = generated.get_json()["id"]
    result = client.post(f"/api/workflows/{wid}/execute")
    assert result.status_code == 200
    conn = get_db()
    po_count = conn.execute(
        "SELECT COUNT(*) c FROM purchase_orders WHERE workflow_id=?", (wid,)
    ).fetchone()["c"]
    conn.close()
    assert po_count == 0


def test_workflow_cannot_complete_with_pending_approvals(client):
    submitted = submit(client)
    rid = submitted["id"]
    client.post(f"/api/requests/{rid}/validate")
    wid = client.post(f"/api/requests/{rid}/generate-workflow").get_json()["id"]
    client.post(f"/api/workflows/{wid}/execute")
    workflow = client.get(f"/api/workflows/{wid}").get_json()
    assert workflow["status"] != "completed"
    assert workflow["approvals"]


def test_approval_and_separation_of_duties(client):
    submitted = submit(client)
    rid = submitted["id"]
    wid = client.post(f"/api/requests/{rid}/generate-workflow").get_json()["id"]
    pending = client.get("/api/approvals/pending").get_json()
    assert pending
    for approval in pending:
        conn = get_db()
        employee = conn.execute("SELECT * FROM employees WHERE id=?", (approval["approver_id"],)).fetchone()
        conn.close()
        result = client.post(
            f"/api/approvals/{approval['id']}/approve",
            headers={"X-User-Name": employee["name"], "X-User-Role": employee["role"]},
            json={"comments": "Approved"},
        )
        assert result.status_code == 200
    result = client.post(f"/api/workflows/{wid}/execute")
    assert result.status_code == 200
    workflow = client.get(f"/api/workflows/{wid}").get_json()
    assert workflow["status"] == "completed"


def test_dependencies_prevent_purchase_before_approval(client):
    submitted = submit(client)
    rid = submitted["id"]
    wid = client.post(f"/api/requests/{rid}/generate-workflow").get_json()["id"]
    result = client.post(f"/api/workflows/{wid}/execute").get_json()
    po_steps = [step for step in client.get(f"/api/workflows/{wid}").get_json()["steps"]
                if step["step_type"] == "procurement"]
    assert po_steps
    assert po_steps[0]["status"] in ("pending", "blocked")
