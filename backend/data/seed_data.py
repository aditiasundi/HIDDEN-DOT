import csv
import json
from pathlib import Path


BASE = Path(__file__).resolve().parent

EMPLOYEES = [
    {"id": "EMP001", "name": "Aarav Mehta", "department": "IT & AI", "role": "department_manager", "manager_id": "", "on_leave": 0, "available": 1},
    {"id": "EMP002", "name": "Neha Kapoor", "department": "Finance", "role": "finance", "manager_id": "", "on_leave": 0, "available": 1},
    {"id": "EMP003", "name": "Rohan Iyer", "department": "Procurement", "role": "procurement", "manager_id": "", "on_leave": 0, "available": 1},
    {"id": "EMP004", "name": "Meera Shah", "department": "Operations", "role": "department_manager", "manager_id": "", "on_leave": 0, "available": 1},
    {"id": "EMP005", "name": "Vikram Rao", "department": "Director Office", "role": "director", "manager_id": "", "on_leave": 0, "available": 1},
    {"id": "EMP006", "name": "Ishita Bose", "department": "Administration", "role": "admin", "manager_id": "", "on_leave": 0, "available": 1},
    {"id": "EMP007", "name": "Kabir Sen", "department": "Finance", "role": "finance_delegate", "manager_id": "EMP002", "on_leave": 0, "available": 1},
    {"id": "EMP008", "name": "Tara Joshi", "department": "IT & AI", "role": "requester", "manager_id": "EMP001", "on_leave": 0, "available": 1},
]

DEPARTMENTS = [
    {"id": "D01", "name": "IT & AI", "manager_id": "EMP001", "budget_inr": 1200000},
    {"id": "D02", "name": "Finance", "manager_id": "EMP002", "budget_inr": 3000000},
    {"id": "D03", "name": "Procurement", "manager_id": "EMP003", "budget_inr": 5000000},
    {"id": "D04", "name": "Operations", "manager_id": "EMP004", "budget_inr": 2000000},
]

VENDORS = [
    {"id": "V001", "name": "TechOrbit Supplies", "status": "approved", "approved": 1, "category": "IT Hardware", "risk_rating": "low"},
    {"id": "V002", "name": "OfficeValue India", "status": "approved", "approved": 1, "category": "General", "risk_rating": "low"},
    {"id": "V003", "name": "Unverified Systems", "status": "blacklisted", "approved": 0, "category": "IT Hardware", "risk_rating": "high"},
]

POLICIES = {
    "P01": "All capital and consequential purchases require approval by the departmental manager and the Finance approver.",
    "P02": "Purchases above Rs. 5,00,000 require Director approval. Purchases above Rs. 20,00,000 require an additional procurement committee review.",
    "P03": "The requester may not approve their own consequential financial request.",
    "P04": "Department budgets must not be exceeded. The available budget is the authorized quarterly amount less committed and spent amounts.",
    "P05": "Purchases from blacklisted vendors are prohibited. Only approved vendors may receive purchase orders.",
    "P06": "At least two quotations are required for purchases above Rs. 1,00,000. Purchase splitting to evade approval or quotation thresholds is prohibited.",
    "P07": "Financial approvals may be delegated only to an available employee with the same authority. The original approver must remain recorded.",
    "P08": "Procurement tasks must meet a 48-hour standard SLA. Approval waiting time must be separately recorded.",
    "P09": "Sensitive or consequential access requires explicit human authorisation and a complete audit record.",
    "P10": "Completed workflows and purchase records must be retained in the system for operational audit purposes.",
}


def ensure_fallback_data() -> None:
    (BASE / "org").mkdir(parents=True, exist_ok=True)
    (BASE / "policies").mkdir(parents=True, exist_ok=True)
    (BASE / "requests").mkdir(parents=True, exist_ok=True)
    (BASE / "history").mkdir(parents=True, exist_ok=True)

    org = BASE / "org"
    if not (org / "company.json").exists():
        (org / "company.json").write_text(json.dumps({
            "name": "Hidden Dot Pvt Ltd", "employees": 120, "departments": 7,
            "currency": "INR", "simulation_date": "2026-12-05"
        }, indent=2), encoding="utf-8")
    if not (org / "employees.csv").exists():
        with (org / "employees.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=EMPLOYEES[0].keys())
            writer.writeheader()
            writer.writerows(EMPLOYEES)
    if not (org / "budgets_2026Q4.csv").exists():
        with (org / "budgets_2026Q4.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["department", "period", "allocated_inr", "spent_inr", "available_inr"])
            writer.writeheader()
            for dep in DEPARTMENTS:
                spent = 0
                writer.writerow({"department": dep["name"], "period": "2026Q4",
                                 "allocated_inr": dep["budget_inr"], "spent_inr": spent,
                                 "available_inr": dep["budget_inr"] - spent})
    if not (org / "vendors.csv").exists():
        with (org / "vendors.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=VENDORS[0].keys())
            writer.writeheader()
            writer.writerows(VENDORS)

    policy_dir = BASE / "policies"
    for policy_id, text in POLICIES.items():
        path = policy_dir / f"{policy_id}.txt"
        if not path.exists():
            path.write_text(text, encoding="utf-8")

    requests_dir = BASE / "requests"
    if not (requests_dir / "inbox.json").exists():
        (requests_dir / "inbox.json").write_text(json.dumps([
            {"id": "REQ-DEMO-001", "title": "Laptops for AI and ML team",
             "text": "We need 15 laptops for the AI and ML department. Estimated cost is Rs. 9,00,000. Please arrange before the next semester.",
             "requester": "Tara Joshi", "department": "IT & AI", "source": "email"}
        ], indent=2), encoding="utf-8")
    if not (requests_dir / "inbox.txt").exists():
        (requests_dir / "inbox.txt").write_text(
            "We need 15 laptops for the AI and ML department. Estimated cost is Rs. 9,00,000.",
            encoding="utf-8")
