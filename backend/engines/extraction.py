import re
from typing import Dict, List, Tuple

import requests as http_requests


DEPARTMENTS = ["IT & AI", "AI and ML", "Finance", "Procurement", "Operations", "Human Resources", "Administration"]
ITEMS = ["laptop", "laptops", "server", "software", "training", "consulting", "machine", "printer"]


def extract_with_ollama(text: str, model: str = "llama3.2:3b") -> Dict:
    prompt = (
        "Extract a JSON object only with keys title, request_type, requester, department, "
        "business_purpose, item_or_service, quantity, estimated_inr, vendor, deadline, urgency, "
        "supporting_documentation, missing_information, confidence. "
        "Never invent values. Business request: " + text
    )
    try:
        response = http_requests.post("http://127.0.0.1:11434/api/generate",
                                      json={"model": model, "prompt": prompt, "stream": False}, timeout=2)
        response.raise_for_status()
        data = response.json()
        import json
        match = re.search(r"\{.*\}", data.get("response", ""), re.DOTALL)
        if match:
            parsed = json.loads(match.group(0))
            parsed["_provider"] = "ollama"
            return parsed
    except Exception:
        pass
    return {}


def deterministic_extract(text: str, requester: str = "", department_hint: str = "") -> Dict:
    lower = text.lower()
    amount_match = re.search(r"(?:rs\.?|inr|₹)\s*([\d,]+(?:\.\d+)?)", lower)
    amount = None
    if amount_match:
        amount = float(amount_match.group(1).replace(",", ""))
    quantity_match = re.search(r"\b(\d{1,5})\s+(laptops?|servers?|printers?|machines?|licenses?)\b", lower)
    quantity = int(quantity_match.group(1)) if quantity_match else None

    department = department_hint or ""
    for candidate in DEPARTMENTS:
        if candidate.lower() in lower:
            department = "IT & AI" if candidate in ("AI and ML",) else candidate
            break

    item = None
    for candidate in ITEMS:
        if candidate in lower:
            item = candidate.rstrip("s") if candidate != "software" else candidate
            break

    request_type = "procurement"
    if any(word in lower for word in ["leave", "absence", "vacation"]):
        request_type = "leave"
    elif any(word in lower for word in ["access", "permission", "credential"]):
        request_type = "access"

    urgency = "high" if any(word in lower for word in ["urgent", "asap", "immediately"]) else "normal"
    deadline = None
    deadline_match = re.search(r"(before|by)\s+([^.!]+)", lower)
    if deadline_match:
        deadline = deadline_match.group(2).strip()

    missing: List[str] = []
    if not requester:
        missing.append("requester")
    if not department:
        missing.append("department")
    if item is None:
        missing.append("item_or_service")
    if quantity is None:
        missing.append("quantity")
    if amount is None:
        missing.append("estimated_inr")

    title = text.strip().split(".")[0][:100]
    confidence = max(0.0, 1.0 - (len(missing) * 0.12))
    return {
        "title": title,
        "request_type": request_type,
        "requester": requester or None,
        "department": department or None,
        "business_purpose": "AI and ML department enablement" if "ai" in lower or "ml" in lower else None,
        "item_or_service": item,
        "quantity": quantity,
        "estimated_inr": amount,
        "vendor": None,
        "deadline": deadline,
        "urgency": urgency,
        "supporting_documentation": [],
        "missing_information": missing,
        "required_clarifications": [f"Please provide {field}" for field in missing],
        "confidence": round(confidence, 2),
        "_provider": "deterministic",
    }


def extract_request(text: str, requester: str = "", department: str = "", use_ollama: bool = False) -> Dict:
    ollama_data = extract_with_ollama(text) if use_ollama else {}
    base = deterministic_extract(text, requester, department)
    if ollama_data:
        for key, value in ollama_data.items():
            if key != "_provider" and value not in (None, "", []):
                base[key] = value
        base["_provider"] = ollama_data["_provider"]
    return base
