import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", BASE_DIR / "data" / "meridian.db"))
SIMULATION_DATE = os.getenv("SIMULATION_DATE", "2026-12-05")
SLA_HOURS = int(os.getenv("SLA_HOURS", "48"))
MAX_EXECUTION_RETRIES = int(os.getenv("MAX_EXECUTION_RETRIES", "3"))

