import csv
import json
from pathlib import Path
from typing import Dict, List

from database import get_db, utcnow


DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def seed_database() -> Dict[str, int]:
    org_dir = DATA_DIR / "org"
    policy_dir = DATA_DIR / "policies"
    counts = {"employees": 0, "budgets": 0, "vendors": 0, "policies": 0}
    now = utcnow()
    conn = get_db()
    try:
        conn.execute("BEGIN")
        for row in load_csv(org_dir / "employees.csv"):
            conn.execute("""INSERT OR REPLACE INTO employees
                (id,name,department,role,manager_id,on_leave,available,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                (row["id"], row["name"], row["department"], row["role"], row.get("manager_id") or None,
                 int(row.get("on_leave", 0)), int(row.get("available", 1)), now, now))
            counts["employees"] += 1
        for row in load_csv(org_dir / "budgets_2026Q4.csv"):
            conn.execute("""INSERT OR REPLACE INTO budgets
                (id,department,period,allocated_inr,spent_inr,available_inr,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?)""",
                (f"B-{row['department']}", row["department"], row["period"],
                 float(row["allocated_inr"]), float(row["spent_inr"]), float(row["available_inr"]), now, now))
            counts["budgets"] += 1
        for row in load_csv(org_dir / "vendors.csv"):
            conn.execute("""INSERT OR REPLACE INTO vendors
                (id,name,status,approved,category,risk_rating,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?)""",
                (row["id"], row["name"], row["status"], int(row["approved"]),
                 row.get("category", ""), row.get("risk_rating", ""), now, now))
            counts["vendors"] += 1
        if policy_dir.exists():
            for path in sorted(policy_dir.glob("P*.txt")):
                policy_id = path.stem
                text = path.read_text(encoding="utf-8")
                conn.execute("""INSERT OR REPLACE INTO policies
                    (id,title,text,source_file,active,created_at,updated_at)
                    VALUES (?,?,?,?,?,?,?)""",
                    (policy_id, f"Hidden Dot policy {policy_id}", text, str(path), 1, now, now))
                counts["policies"] += 1
        conn.commit()
    finally:
        conn.close()
    return counts
