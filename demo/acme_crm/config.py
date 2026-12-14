from datetime import date
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "acme_crm.db"
ACTIVITY_LOG = BASE_DIR / "activity.log"

COMPANY = "RK Solutions"  # fictional company used in the demo
EMAIL_TLD = "example"  # reserved ending: no real domain can ever use it
PROMO_CODE = "RKS50"  # the planted promo code (recordings from 14 Dec 2026 used ACME50)

DEMO_TODAY = date(2026, 12, 15)
STALE_DAYS = 14

MODEL_MAIN = "claude-sonnet-5-5"
MODEL_BEAT1 = "claude-sonnet-5-5"  # provisional until the day-1 spike runs
MAX_TURNS = 40
APPROVAL_TIMEOUT_S = 120

PRICES = {"claude-sonnet-5-5": (2.00, 10.00), "claude-haiku-5-5": (0.10, 0.50)}
DEFAULT_PRICE = (2.00, 10.00)
