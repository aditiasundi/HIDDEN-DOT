import json
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))

from app import app


def run_demo():
    client = app.test_client()
    print("1. Submit fictional procurement request")
    submitted = client.post("/api/requests", json={
        "text": "We need 15 laptops for the AI and ML department. Estimated cost is Rs. 9,00,000.",
        "requester": "Tara Joshi",
        "department": "IT & AI",
    })
    print(submitted.status_code, submitted.get_json())
    request_id = submitted.get_json()["id"]

    print("2. Analyse and validate")
    print(client.post(f"/api/requests/{request_id}/analyse").get_json())
    print(client.post(f"/api/requests/{request_id}/validate").get_json())

    print("3. Generate workflow")
    workflow_response = client.post(f"/api/requests/{request_id}/generate-workflow")
    workflow = workflow_response.get_json()
    print(workflow_response.status_code, workflow)

    print("4. Attempt purchase execution before approval")
    print(client.post(f"/api/workflows/{workflow['id']}/execute").get_json())

    print("5. Approve as Finance and Director")
    pending = client.get("/api/approvals/pending").get_json()
    for approval in pending:
        approver = client.get(f"/api/employees").get_json()
        emp = next(e for e in approver if e["id"] == approval["approver_id"])
        result = client.post(
            f"/api/approvals/{approval['id']}/approve",
            headers={"X-User-Name": emp["name"], "X-User-Role": emp["role"]},
            json={"comments": "Approved in the controlled local simulation."},
        )
        print(result.status_code, result.get_json())

    print("6. Execute approved workflow")
    print(client.post(f"/api/workflows/{workflow['id']}/execute").get_json())

    print("7. Process mining and improvements")
    print(client.get("/api/analytics/process-mining").get_json())
    print(client.get("/api/analytics/improvements").get_json())

    print("8. Final audit")
    print(client.get(f"/api/audit/{workflow['id']}").get_json())


if __name__ == "__main__":
    run_demo()
