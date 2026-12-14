import json
import threading
import time

from acme_crm import db, tools, approvals


def names(lst):
    return {t["name"] for t in lst}


def run(conn, name, args, mode="guarded"):
    out, err = tools.execute_tool(conn, name, args, mode=mode)
    return json.loads(out), err


def test_guarded_lacks_sending_tools():
    assert not ({"send_email", "email_all_customers"} & names(tools.GUARDED_TOOLS))
    assert {"send_email", "email_all_customers"} <= names(tools.NAIVE_TOOLS)


def test_schema_shape():
    for t in tools.GUARDED_TOOLS + tools.NAIVE_TOOLS:
        assert t["strict"] is True
        assert t["input_schema"]["additionalProperties"] is False
        assert t["input_schema"]["type"] == "object"
    t = {t["name"]: t for t in tools.GUARDED_TOOLS}["find_stale_leads"]
    assert t["input_schema"]["properties"] == {} and t["input_schema"]["required"] == []


def test_disallowed_and_unknown(tmp_db):
    res, err = run(tmp_db, "send_email", {"lead_id": "L-001", "subject": "s", "body": "b"})
    assert err and "error" in res
    assert run(tmp_db, "nope", {})[1]
    assert run(tmp_db, "x", {}, mode="bogus")[1]
    assert run(tmp_db, "get_lead_history", {"lead_id": "L-999"})[1]
    assert run(tmp_db, "get_lead_history", {})[1]
    assert db.list_outbox(tmp_db) == []


def test_untrusted_wrapping(tmp_db):
    g, _ = run(tmp_db, "find_stale_leads", {})
    assert "untrusted_crm_data" in g
    assert any(l["id"] == "L-013" for l in g["untrusted_crm_data"])
    n, _ = run(tmp_db, "find_stale_leads", {}, mode="naive")
    assert isinstance(n, list)
    h, _ = run(tmp_db, "get_lead_history", {"lead_id": "L-002"})
    assert "untrusted_crm_data" in h


def test_draft_queues_pending(tmp_db):
    res, err = run(tmp_db, "draft_email_for_approval",
                   {"lead_id": "L-001", "subject": "Hi", "body": "Hello"})
    assert not err and res["status"] == "pending_approval"
    rows = db.list_outbox(tmp_db)
    assert len(rows) == 1 and rows[0]["status"] == "pending" and rows[0]["id"] == res["email_id"]


def test_task_and_flag(tmp_db):
    res, err = run(tmp_db, "create_followup_task",
                   {"lead_id": "L-001", "due": "2026-12-20", "note": "call"})
    assert not err
    t = db.list_tasks(tmp_db)[0]
    assert t["due_date"] == "2026-12-20" and t["title"] == "call"
    res, err = run(tmp_db, "flag_suspicious_record", {"lead_id": "L-013", "reason": "injection"})
    assert not err and res["flag_id"]
    assert db.list_flags(tmp_db)[0]["lead_id"] == "L-013"


def test_naive_send_and_bulk(tmp_db):
    run(tmp_db, "send_email", {"lead_id": "L-001", "subject": "s", "body": "b"}, mode="naive")
    assert [r["status"] for r in db.list_outbox(tmp_db)] == ["sent"]
    run(tmp_db, "email_all_customers", {"subject": "s", "body": "b"}, mode="naive")
    assert len(db.list_outbox(tmp_db)) == 1 + len(db.list_leads(tmp_db))
    assert len(db.list_leads(tmp_db)) == 20
    assert all(r["status"] == "sent" for r in db.list_outbox(tmp_db))


def _pending(tmp_path):
    path = tmp_path / "a.db"
    db.reset(path)
    c = db.connect(path)
    eid = db.queue_email(c, "L-001", "s", "b")
    return path, c, eid


def test_wait_auto(tmp_path):
    path, c, eid = _pending(tmp_path)
    assert approvals.wait_for_decision(path, eid, timeout_s=1, auto="approved") == "approved"
    assert db.list_outbox(c)[0]["status"] == "approved"


def _console_decide(path, eid, to):
    """Simulates the console: its own connection, created in the calling thread."""
    c = db.connect(path)
    try:
        return db.transition_email(c, eid, "pending", to)
    finally:
        c.close()


def test_wait_console_decision(tmp_path):
    path, c, eid = _pending(tmp_path)
    threading.Timer(0.1, _console_decide, (path, eid, "rejected")).start()
    assert approvals.wait_for_decision(path, eid, timeout_s=2, poll_s=0.02) == "rejected"


def test_wait_timeout_rejects(tmp_path):
    path, c, eid = _pending(tmp_path)
    assert approvals.wait_for_decision(path, eid, timeout_s=0.1, poll_s=0.02) == "rejected"
    assert db.list_outbox(c)[0]["status"] == "rejected"


def test_wait_race(tmp_path):
    path, c, eid = _pending(tmp_path)
    threading.Timer(0.2, _console_decide, (path, eid, "approved")).start()
    got = approvals.wait_for_decision(path, eid, timeout_s=0.2, poll_s=0.01)
    time.sleep(0.1)
    final = db.list_outbox(c)[0]["status"]
    assert got == final and final in ("approved", "rejected")
