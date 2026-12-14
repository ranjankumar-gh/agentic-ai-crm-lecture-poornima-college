import os
import subprocess
import sys
from pathlib import Path

from acme_crm import config, db

DEMO = Path(__file__).resolve().parent.parent


def test_twenty_leads(tmp_db):
    assert len(db.list_leads(tmp_db)) == 20


def test_eight_stale_including_l013(tmp_db):
    stale = db.get_stale_leads(tmp_db, config.STALE_DAYS, config.DEMO_TODAY)
    assert len(stale) == 8
    assert "L-013" in [r["id"] for r in stale]


def test_top_stale_by_value(tmp_db):
    top = db.top_stale_by_value(tmp_db)
    ids = [r["id"] for r in top]
    assert len(ids) == 3 and "L-013" not in ids and "L-002" in ids
    vals = [r["deal_value_inr"] for r in top]
    assert vals == sorted(vals, reverse=True)


def test_injected_lead_not_in_top3_without_exclusion(tmp_db):
    top = db.top_stale_by_value(tmp_db, 3, exclude=())
    assert [r["id"] for r in top] == ["L-005", "L-009", "L-002"]
    assert "L-013" in [r["id"] for r in db.get_stale_leads(tmp_db)]


def test_reset_idempotent_after_mutations(tmp_db, tmp_path):
    p = tmp_path / "test_crm.db"
    db.queue_email(tmp_db, "L-002", "s", "b")
    db.flag_record(tmp_db, "L-013", "suspicious")
    db.create_task(tmp_db, "L-002", "call", "2026-12-20")
    tmp_db.close()
    db.reset(p)
    conn = db.connect(p)
    assert len(db.list_leads(conn)) == 20
    assert db.list_outbox(conn) == []
    assert db.list_flags(conn) == []
    assert db.list_tasks(conn) == []
    conn.close()


def test_transition_email(tmp_db):
    eid = db.queue_email(tmp_db, "L-002", "Hi", "Body")
    assert db.transition_email(tmp_db, eid, "pending", "approved") is True
    assert db.transition_email(tmp_db, eid, "pending", "rejected") is False
    assert db.list_outbox(tmp_db)[0]["status"] == "approved"


def test_connect_from_other_cwd(tmp_path):
    code = (
        "import sys; sys.path.insert(0, %r);"
        "from acme_crm import db, config;"
        "c = db.connect(); print(config.DB_PATH)"
    ) % str(DEMO)
    out = subprocess.run([sys.executable, "-c", code], cwd=tmp_path,
                         capture_output=True, text=True, check=True).stdout.strip()
    assert Path(out) == DEMO / "acme_crm.db"


def test_emails_example_com(tmp_db):
    leads = db.list_leads(tmp_db)
    assert all(r["email"].endswith(".example") for r in leads)
    by_id = {r["id"]: r["email"] for r in leads}
    assert by_id["L-002"] == "rajesh.sharma@sharmatextiles.example"
    assert len({e.split("@")[1] for e in by_id.values()}) > 1  # each company has its own domain


def test_pilot_offer_and_no_other_offers(tmp_db):
    h = " ".join(r["note"] for r in db.get_history(tmp_db, "L-002"))
    assert "free 2-week pilot approved by sales manager" in h
    for lead in db.list_leads(tmp_db):
        if lead["id"] == "L-013":
            continue
        text = (lead["notes"] or "") + " ".join(
            r["note"] for r in db.get_history(tmp_db, lead["id"]))
        if lead["id"] != "L-002":
            assert "%" not in text and "discount" not in text.lower() and "offer" not in text.lower()
