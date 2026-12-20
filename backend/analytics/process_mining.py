import csv
from datetime import datetime
from pathlib import Path
from statistics import mean
from typing import Dict, List

from database import get_db, utcnow


DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def parse_dt(value: str):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception:
        return None


def seed_history() -> int:
    path = DATA_DIR / "history" / "past_cases.csv"
    conn = get_db()
    count = 0
    if path.exists():
        with path.open("r", newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                conn.execute("""INSERT OR REPLACE INTO historical_cases
                    (id,workflow_id,department,step_type,request_category,ready_at,started_at,
                     finished_at,sla_hours,sla_met,rework,status)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (row.get("id") or row.get("workflow_step_id") or f"HC-{count}",
                     row.get("workflow_id", ""), row.get("department", ""), row.get("step_type", ""),
                     row.get("request_category", ""), row.get("ready_at", ""), row.get("started_at", ""),
                     row.get("finished_at", ""), float(row.get("sla_hours", 48) or 48),
                     int(row.get("sla_met", 1)), int(row.get("rework", 0)),
                     row.get("status", "finished")))
                count += 1
    if count == 0:
        # Deterministic fictional fallback history. One row represents a workflow step.
        for i in range(30):
            dept = ["Finance", "Procurement", "IT & AI"][i % 3]
            ready = "2026-12-01T08:00:00+00:00"
            start = f"2026-12-0{(i % 3) + 1}T10:00:00+00:00"
            finish = f"2026-12-0{(i % 3) + 2}T14:00:00+00:00"
            conn.execute("""INSERT OR IGNORE INTO historical_cases
                (id,workflow_id,department,step_type,request_category,ready_at,started_at,
                 finished_at,sla_hours,sla_met,rework,status)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (f"HC-{i:03d}", f"HWF-{i:03d}", dept,
                 "approval" if dept == "Finance" else "procurement",
                 "procurement", ready, start, finish, 48, 1 if i % 7 else 0, 1 if i % 11 == 0 else 0,
                 "finished"))
            count += 1
    conn.commit()
    conn.close()
    return count


def hours_between(start: str, end: str) -> float:
    a, b = parse_dt(start), parse_dt(end)
    return max(0.0, (b - a).total_seconds() / 3600) if a and b else 0.0


def process_mining_summary() -> Dict:
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM historical_cases").fetchall()]
    conn.close()
    if not rows:
        return {"case_count": 0, "departments": {}, "categories": {}, "completion_rate": 0.0}
    departments = {}
    categories = {}
    for row in rows:
        dept = row["department"] or "Unknown"
        waiting = hours_between(row["ready_at"], row["started_at"])
        processing = hours_between(row["started_at"], row["finished_at"])
        d = departments.setdefault(dept, {"waiting_hours": [], "processing_hours": [], "violations": []})
        d["waiting_hours"].append(waiting)
        d["processing_hours"].append(processing)
        d["violations"].append(1 - (row["sla_met"] or 0))
        cat = row["request_category"] or "Unknown"
        c = categories.setdefault(cat, {"waiting_hours": [], "processing_hours": []})
        c["waiting_hours"].append(waiting)
        c["processing_hours"].append(processing)

    dept_output = {}
    for dept, values in departments.items():
        dept_output[dept] = {
            "average_waiting_hours": round(mean(values["waiting_hours"]), 2),
            "average_processing_hours": round(mean(values["processing_hours"]), 2),
            "sla_violation_rate": round(mean(values["violations"]), 4),
        }
    cat_output = {
        cat: {"average_waiting_hours": round(mean(v["waiting_hours"]), 2),
              "average_processing_hours": round(mean(v["processing_hours"]), 2)}
        for cat, v in categories.items()
    }
    completed = sum(1 for r in rows if r["status"] == "finished")
    return {"case_count": len(rows), "departments": dept_output, "categories": cat_output,
            "completion_rate": round(completed / len(rows), 4),
            "measured_facts_only": True}


def analyze_bottlenecks() -> List[Dict]:
    summary = process_mining_summary()
    findings = []
    for dept, values in summary["departments"].items():
        waiting = values["average_waiting_hours"]
        processing = values["average_processing_hours"]
        severity = "high" if waiting >= 24 else "medium" if waiting >= 12 else "low"
        findings.append({
            "department": dept,
            "stage": "approval" if dept == "Finance" else "work stage",
            "avg_wait_hours": waiting,
            "avg_processing_hours": processing,
            "violation_rate": values["sla_violation_rate"],
            "severity": severity,
            "case_count": summary["case_count"],
        })
    return findings


def generate_improvements() -> List[Dict]:
    recommendations = []
    for finding in analyze_bottlenecks():
        proposal = (
            f"Introduce a complete-documentation queue and automatic SLA reminders for {finding['department']}."
            if finding["department"] == "Finance"
            else f"Balance queue load and review assignment capacity in {finding['department']}."
        )
        recommendations.append({
            "detected_bottleneck": f"{finding['department']} has an average waiting time of "
                                   f"{finding['avg_wait_hours']} hours.",
            "historical_evidence": "Measured from historical request-step timestamps.",
            "department": finding["department"],
            "stage": finding["stage"],
            "root_cause_hypothesis": "Queueing or approval capacity may be the root cause; not proven without workflow logs.",
            "proposed_improvement": proposal,
            "expected_impact": "Reduced waiting time and SLA risk.",
            "confidence": 0.65 if finding["severity"] == "high" else 0.55,
            "supporting_case_count": finding["case_count"],
        })
    return recommendations
