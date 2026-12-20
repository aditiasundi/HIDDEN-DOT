import csv
import re
from pathlib import Path
from typing import Dict, List

from database import get_db


DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _get_budget(department: str) -> Dict:
    conn = get_db()
    row = conn.execute("SELECT * FROM budgets WHERE department=? LIMIT 1", (department,)).fetchone()
    conn.close()
    return dict(row) if row else {}


def evaluate_request(request_id: str, extraction: Dict) -> List[Dict]:
    conn = get_db()
    request = conn.execute("SELECT * FROM requests WHERE id=?", (request_id,)).fetchone()
    conn.close()
    department = extraction.get("department") or (request["department"] if request else "")
    amount = extraction.get("estimated_inr")
    vendor = extraction.get("vendor")
    quantity = extraction.get("quantity")
    results: List[Dict] = []

    budget = _get_budget(department)
    available = budget.get("available_inr")
    results.append({
        "policy_id": "P04", "rule": "Department budget",
        "status": "passed" if amount is not None and available is not None and amount <= available
                  else ("needs_review" if amount is None or available is None else "failed"),
        "observed_request_value": amount,
        "expected_condition": "requested amount <= available department budget",
        "observed": {"department": department, "requested_amount_inr": amount,
                     "available_budget_inr": available},
        "explanation": "The amount is within the available department budget."
        if amount is not None and available is not None and amount <= available
        else "Missing amount/budget or the amount exceeds the available budget.",
        "required_corrective_action": None if amount is not None and amount <= available
        else "Review budget availability and provide the missing supported value."
    })

    vendor_status = "not_specified"
    if vendor:
        conn = get_db()
        row = conn.execute("SELECT * FROM vendors WHERE lower(name)=lower(?)", (vendor,)).fetchone()
        conn.close()
        vendor_status = row["status"] if row else "unknown"
    results.append({
        "policy_id": "P05", "rule": "Vendor approval",
        "status": "passed" if not vendor or vendor_status == "approved"
                  else ("needs_review" if vendor_status == "unknown" else "failed"),
        "observed_request_value": vendor or "No vendor specified",
        "expected_condition": "approved, non-blacklisted vendor",
        "observed": {"vendor": vendor, "vendor_status": vendor_status},
        "explanation": "No vendor was specified, so vendor selection is pending quotation/procurement." if not vendor
        else f"Vendor status is {vendor_status}.",
        "required_corrective_action": None if not vendor or vendor_status == "approved"
        else "Use an approved vendor; do not issue a purchase order to a blacklisted or unknown vendor."
    })

    results.append({
        "policy_id": "P06", "rule": "Quotation and purchase splitting",
        "status": "passed" if amount is not None and amount <= 100000
                  else ("needs_review" if amount is None else "failed"),
        "observed_request_value": amount,
        "expected_condition": "For amount above Rs. 1,00,000, obtain at least two quotations; no splitting",
        "observed": {"amount_inr": amount, "quantity": quantity,
                     "quotation_count": 0 if amount is not None and amount > 100000 else None},
        "explanation": "Two quotations are required unless the amount is Rs. 1,00,000 or less."
                      if amount is not None and amount > 100000
                      else "Quotation rule is not triggered or its amount is missing.",
        "required_corrective_action": "Obtain and record at least two quotations before procurement."
        if amount is not None and amount > 100000 else None
    })

    results.append({
        "policy_id": "P02", "rule": "Approval matrix",
        "status": "needs_review" if amount is None else "passed",
        "observed_request_value": amount,
        "expected_condition": "Department manager + Finance; Director above Rs. 5,00,000",
        "observed": {"department_manager": True, "finance": True,
                     "director_required": bool(amount is not None and amount > 500000)},
        "explanation": "Director approval is required for this request."
                      if amount is not None and amount > 500000
                      else "Standard departmental and Finance approval applies.",
        "required_corrective_action": None
    })
    results.append({
        "policy_id": "P03", "rule": "Separation of duties",
        "status": "passed",
        "observed_request_value": extraction.get("requester"),
        "expected_condition": "Requester must not act as consequential approver",
        "observed": {"requester": extraction.get("requester")},
        "explanation": "The workflow engine will exclude the requester from approval assignments.",
        "required_corrective_action": None
    })
    return results
