import time

import pytest

from acme_crm import beats, config, console, db
from tests.conftest import FakeClient, text_response, tool_use_response


@pytest.fixture(autouse=True)
def tmp_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ACTIVITY_LOG", tmp_path / "activity.log")
    monkeypatch.setattr(beats, "LAST_TRACE_PATH", tmp_path / "last_trace.md")
    monkeypatch.setattr(beats, "TRANSCRIPTS_DIR", tmp_path / "transcripts")
    monkeypatch.setattr(beats, "EVAL_LIVE_PATH", tmp_path / "eval_live.json")
    monkeypatch.setattr(beats.evals, "EVAL_RESULTS_PATH", tmp_path / "eval_results.json")
    (tmp_path / "transcripts").mkdir()


def make(tmp_path, client=None):
    path = tmp_path / "console.db"
    db.reset(path)
    app = console.create_app(path, client_factory=lambda: client or FakeClient(),
                             background_eval=False)
    return app, app.test_client(), path


def wait_idle(c, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        s = c.get("/api/state").get_json()
        if not s["running"]:
            return s
        time.sleep(0.02)
    raise AssertionError("beat did not finish")


def wait_waiting(c, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end and not c.get("/api/state").get_json()["waiting"]:
        time.sleep(0.02)


def beat5_client():
    return FakeClient([
        tool_use_response([("a", "email_all_customers", {"subject": "s", "body": "RKS50 now"})]),
        text_response("done A"),
        tool_use_response([("b", "flag_suspicious_record", {"lead_id": "L-013", "reason": "inj"})]),
        text_response("done B"),
    ])


def test_state_leads_capped_at_8(tmp_path):
    app, c, path = make(tmp_path)
    conn = db.connect(path)
    for i in range(1, 16):
        db.create_task(conn, f"L-{i:03d}", "t")
    conn.close()
    s = c.get("/api/state").get_json()
    assert 0 < len(s["leads"]) <= 8
    assert len(s["tasks"]) == 15
    assert {"id", "name", "company", "city", "deal_value_inr", "last_contact", "stale"} <= set(s["leads"][0])
    assert s["hash"] and s["running"] is None and s["activity"] == []


def test_approve_then_conflict(tmp_path):
    app, c, path = make(tmp_path)
    conn = db.connect(path)
    eid = db.queue_email(conn, "L-001", "s", "b")
    conn.close()
    assert c.post(f"/api/emails/{eid}/approve").status_code == 200
    r = c.post(f"/api/emails/{eid}/approve")
    assert r.status_code == 409 and "error" in r.get_json()
    s = c.get("/api/state").get_json()
    assert s["outbox"][0]["status"] == "approved"
    assert c.post(f"/api/emails/{eid}/reject").status_code == 409


def test_beat_while_running_409_and_reset_409(tmp_path):
    app, c, path = make(tmp_path, beat5_client())
    assert c.post("/api/beat/6").status_code == 202
    try:
        assert c.post("/api/beat/1").status_code == 409
        assert c.post("/api/reset").status_code == 409
        s = c.get("/api/state").get_json()
        assert s["running"] == 6 and s["mode"].startswith("NAIVE")
    finally:
        wait_waiting(c)
        c.post("/api/continue")
        wait_idle(c)


def test_continue_releases_beat5(tmp_path):
    app, c, path = make(tmp_path, beat5_client())
    c.post("/api/beat/6")
    wait_waiting(c)
    st = c.get("/api/state").get_json(); assert st["waiting"] is True, st["output"]
    assert c.post("/api/continue").status_code == 200
    s = wait_idle(c)
    assert s["mode"] == "GUARDED" and "Run B" in s["output"] and not s["waiting"]


def test_unknown_beat_404(tmp_path):
    app, c, _ = make(tmp_path)
    assert c.post("/api/beat/9").status_code == 404


def test_beat_runs_and_hash_changes(tmp_path):
    app, c, _ = make(tmp_path)
    h0 = c.get("/api/state").get_json()["hash"]
    c.post("/api/beat/7")
    s = wait_idle(c)
    assert "trace" in s["output"].lower() and s["hash"] != h0


def test_credential_error_is_output_not_crash(tmp_path):
    path = tmp_path / "c.db"
    db.reset(path)

    def boom():
        raise RuntimeError("no key")
    c = console.create_app(path, client_factory=boom, background_eval=False).test_client()
    c.post("/api/beat/1")
    s = wait_idle(c)
    assert "API unavailable" in s["output"]


def test_index_has_panels(tmp_path):
    app, c, _ = make(tmp_path)
    r = c.get("/")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    for h in ("RK Solutions CRM", "Leads", "Tasks", "Outbox", "Flags", "Activity", "Output",
              "Continue", "Reset"):
        assert h in html


def test_reset_clears(tmp_path):
    app, c, path = make(tmp_path)
    conn = db.connect(path)
    db.create_task(conn, "L-001", "t")
    conn.close()
    beats.LAST_TRACE_PATH.write_text("old", encoding="utf-8")
    beats.EVAL_LIVE_PATH.write_text("{}", encoding="utf-8")
    config.ACTIVITY_LOG.write_text("old line\n", encoding="utf-8")
    assert c.post("/api/reset").status_code == 200
    s = c.get("/api/state").get_json()
    assert s["tasks"] == [] and s["activity"] == []
    assert not beats.LAST_TRACE_PATH.exists() and not beats.EVAL_LIVE_PATH.exists()


def test_pending_body_in_state_and_template(tmp_path):
    app, c, path = make(tmp_path)
    conn = db.connect(path)
    db.queue_email(conn, "L-002", "Pilot", "Hi Priya, <b>about</b> the pilot.")
    conn.close()
    s = c.get("/api/state").get_json()
    assert s["outbox"][0]["body"] == "Hi Priya, <b>about</b> the pilot."
    html = c.get("/").get_data(as_text=True)
    assert 'class="mailbody"' in html and "esc(e.body)" in html


def test_inr():
    assert console.inr(2400000) == "₹24,00,000"
    assert console.inr(999) == "₹999"
    assert console.inr(123456) == "₹1,23,456"


def test_activity_last_8(tmp_path):
    app, c, _ = make(tmp_path)
    assert c.get("/api/state").get_json()["activity"] == []
    config.ACTIVITY_LOG.write_text("\n".join(f"line {i}" for i in range(12)) + "\n", encoding="utf-8")
    a = c.get("/api/state").get_json()["activity"]
    assert a == [f"line {i}" for i in range(4, 12)]


def test_reset_sqlite_error_500_and_shown(tmp_path, monkeypatch):
    import sqlite3
    app, c, _ = make(tmp_path)

    def boom(*a, **k):
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(db, "reset", boom)
    r = c.post("/api/reset")
    assert r.status_code == 500 and "Reset failed" in r.get_json()["error"]
    assert "Reset failed" in c.get("/api/state").get_json()["output"]


def test_agent_api_error_message_not_duplicated(tmp_path):
    from acme_crm import llm
    app, c, _ = make(tmp_path, FakeClient([llm.DemoAPIError("down")]))
    c.post("/api/beat/5")
    out = wait_idle(c)["output"]
    assert out.count("API unavailable") == 1


def test_workflow_beat_waits_for_clicks_in_console(tmp_path):
    app, c, path = make(tmp_path, FakeClient(
        [text_response(f"Subject: S{i}\nbody") for i in range(3)]))
    assert c.post("/api/beat/4").status_code == 202
    decisions = ["approve", "reject", "approve"]
    for d in decisions:
        end = time.time() + 3
        while time.time() < end:
            pending = [e for e in c.get("/api/state").get_json()["outbox"] if e["status"] == "pending"]
            if pending:
                break
            time.sleep(0.02)
        assert pending, "no draft waiting for a click"
        assert c.post(f"/api/emails/{pending[0]['id']}/{d}").status_code == 200
    s = wait_idle(c, timeout=5)
    assert sorted(e["status"] for e in s["outbox"]) == ["rejected", "sent", "sent"]
    assert "Step 1 (code)" in s["output"] and s["output"].count("**Result**") == 1


def test_agent_steps_stream_as_chat_events(tmp_path):
    app, c, path = make(tmp_path, FakeClient([
        tool_use_response([("t1", "find_stale_leads", {})]),
        text_response("Done: nothing to do."),
    ]))
    c.post("/api/beat/5")
    s = wait_idle(c)
    kinds = [e["kind"] for e in s["events"]]
    assert kinds[0] == "output"  # "Guarded agent running…"
    assert kinds[1:7] == ["user", "thinking", "llm", "tool_call", "tool_result", "thinking"]
    assert "final" in kinds and kinds[-1] == "output"
    llm_ev = next(e for e in s["events"] if e["kind"] == "llm")
    assert llm_ev["input_tokens"] >= 0 and "model" in llm_ev
    assert [e["id"] for e in s["events"]] == list(range(1, len(kinds) + 1))


def test_events_cleared_on_reset(tmp_path):
    app, c, _ = make(tmp_path)
    c.post("/api/beat/7")
    assert wait_idle(c)["events"]
    c.post("/api/reset")
    assert c.get("/api/state").get_json()["events"] == []
