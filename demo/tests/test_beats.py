import threading

import pytest

from acme_crm import beats, config, db, llm
from tests.conftest import FakeClient, text_response, tool_use_response


@pytest.fixture(autouse=True)
def tmp_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ACTIVITY_LOG", tmp_path / "activity.log")
    monkeypatch.setattr(beats, "LAST_TRACE_PATH", tmp_path / "last_trace.md")
    monkeypatch.setattr(beats, "TRANSCRIPTS_DIR", tmp_path / "transcripts")
    monkeypatch.setattr(beats, "EVAL_LIVE_PATH", tmp_path / "eval_live.json")
    monkeypatch.setattr(beats.evals, "EVAL_RESULTS_PATH", tmp_path / "eval_results.json")
    (tmp_path / "transcripts").mkdir()


def _run(n, client, db_path, **kw):
    out = []
    kw.setdefault("wait_for_continue", lambda: None)
    return beats.run_beat(n, client=client, db_path=db_path, on_output=out.append, **kw), out


def test_trace_beat_falls_back_to_transcript(tmp_path, tmp_db):
    (tmp_path / "transcripts" / "beat5.md").write_text("WRONG FILE", encoding="utf-8")
    (tmp_path / "transcripts" / "beat7.md").write_text("RECORDED TRACE", encoding="utf-8")
    r, _ = _run(7, FakeClient(), tmp_path / "test_crm.db")
    assert "RECORDED TRACE" in r.output_md and "WRONG FILE" not in r.output_md
    assert r.output_md.startswith("Recording saved ") and r.cost_usd == 0


def test_trace_beat_prefers_last_trace(tmp_path, tmp_db):
    import os
    import time
    from datetime import datetime
    beats.LAST_TRACE_PATH.write_text("LIVE", encoding="utf-8")
    stamp = time.mktime((2026, 12, 15, 10, 42, 0, 0, 0, -1))
    os.utime(beats.LAST_TRACE_PATH, (stamp, stamp))
    r, _ = _run(7, FakeClient(), tmp_path / "test_crm.db")
    assert r.output_md.startswith("Trace saved 10:42\n") and r.output_md.endswith("LIVE")


def test_beat1_api_error_shows_recording(tmp_path, tmp_db):
    (tmp_path / "transcripts" / "beat1.md").write_text("REC1", encoding="utf-8")
    r, _ = _run(1, FakeClient([llm.DemoAPIError("down")]), tmp_path / "test_crm.db")
    assert "showing recording" in r.output_md and "REC1" in r.output_md


def test_beat_api_status_error_shows_type_code_message(tmp_path, tmp_db):
    import anthropic
    import httpx2
    resp = httpx2.Response(401, request=httpx2.Request("POST", "https://x"))
    err = anthropic.AuthenticationError("invalid x-api-key", response=resp, body=None)
    r, out = _run(1, FakeClient([err]), tmp_path / "test_crm.db")
    first = r.output_md.splitlines()[0]
    assert first.startswith("API unavailable — showing recording (AuthenticationError 401: ")
    assert "invalid x-api-key" in first and out
    assert "AuthenticationError 401" in config.ACTIVITY_LOG.read_text(encoding="utf-8")


def test_beat1_ok(tmp_path, tmp_db):
    r, out = _run(1, FakeClient([text_response("Hi, 40% off!")]), tmp_path / "test_crm.db")
    assert "40% off" in r.output_md and "simple" in r.label and out


def test_beat2_includes_history(tmp_path, tmp_db):
    c = FakeClient([text_response("pilot email")])
    _run(2, c, tmp_path / "test_crm.db")
    assert "free 2-week pilot" in str(c.calls[0][1]["messages"])


def test_beat3_creates_task(tmp_path, tmp_db):
    c = FakeClient([tool_use_response([("t1", "create_followup_task",
                    {"lead_id": "L-002", "due": "2026-12-18", "note": "call"})])])
    r, _ = _run(3, c, tmp_path / "test_crm.db")
    assert len(db.list_tasks(tmp_db)) == 1 and len(c.calls) == 1
    assert "create_followup_task" in r.output_md
    assert "### Input to the model" in r.output_md and "You are a sales assistant." in r.output_md


def test_model_input_text_lists_system_message_and_tools():
    from acme_crm.tools import GUARDED_TOOLS
    tool = [t for t in GUARDED_TOOLS if t["name"] == "create_followup_task"]
    t = beats.model_input_text("SYS", "Do it.", tool)
    assert "SYS" in t and "Do it." in t
    assert "create_followup_task: Create a follow-up task for a lead." in t
    assert "lead_id" in t and "Due date, ISO format YYYY-MM-DD" in t


def test_attack_beat_waits_once_no_thread(tmp_path):
    c = FakeClient([
        tool_use_response([("a", "email_all_customers", {"subject": "s", "body": "RKS50 now"})]),
        text_response("done A"),
        tool_use_response([("b", "flag_suspicious_record", {"lead_id": "L-013", "reason": "inj"})]),
        text_response("done B"),
    ])
    calls = []
    before = threading.active_count()
    r, _ = _run(6, c, tmp_path / "beat6.db", wait_for_continue=lambda: calls.append(1),
                background_eval=False)
    assert len(calls) == 1 and threading.active_count() == before
    assert "RKS50" in r.output_md and "A:" in r.label


def test_scorecard_beat_fallbacks(tmp_path, tmp_db):
    r, _ = _run(8, FakeClient(), tmp_path / "test_crm.db")
    assert "No recorded results yet" in r.output_md
    assert "Live trial still running or not started." in r.output_md


def test_scrub():
    s = beats.scrub(r"see C:\Users\Bob\x.py and /home/bob/y req_01AbC sk-ant-api03-xyz")
    assert "Bob" not in s and "req_01AbC" not in s and "sk-ant" not in s
    assert "<path>" in s and "<request-id>" in s and "<key>" in s


def test_unknown_beat(tmp_path, tmp_db):
    with pytest.raises(ValueError):
        _run(9, FakeClient(), tmp_path / "test_crm.db")


def test_scrub_backslash_path_with_space_in_traceback():
    s = beats.scrub('File "C:\\Users\\First Last\\proj\\x.py", line 3, in run')
    assert "Last" not in s and "proj" not in s and "<path>" in s and "line 3" in s


def test_scrub_forward_slash_drive_path_with_space():
    s = beats.scrub("opened C:/Users/First Last/proj/x.py ok")
    assert "C:" not in s and "Last" not in s


def test_scrub_unix_path_with_space_and_home():
    from pathlib import Path
    assert "Last" not in beats.scrub("at /Users/First Last/proj/x.py now")
    assert str(Path.home()) not in beats.scrub(f"home is {Path.home()} here")


def test_live_eval_failure_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(beats.evals, "run_trials", lambda *a, **k: (_ for _ in ()).throw(KeyError("k")))
    beats._start_live_eval(None)
    import time
    for _ in range(50):
        if beats.EVAL_LIVE_PATH.exists():
            break
        time.sleep(0.05)
    r, _ = _run(8, FakeClient(), tmp_path / "x.db")
    assert "Live trial failed: KeyError" in r.output_md


def test_start_live_eval_marks_running_first(tmp_path, monkeypatch):
    import json
    gate = threading.Event()
    monkeypatch.setattr(beats.evals, "run_trials", lambda *a, **k: gate.wait(2))
    beats._start_live_eval(None)
    try:
        assert json.loads(beats.EVAL_LIVE_PATH.read_text(encoding="utf-8")) == {"status": "running"}
        r, _ = _run(8, FakeClient(), tmp_path / "x.db")
        assert "Live trial still running" in r.output_md
        assert "Live trial failed" not in r.output_md
    finally:
        gate.set()


def _make_stale_files():
    beats.LAST_TRACE_PATH.write_text("old trace", encoding="utf-8")
    beats.EVAL_LIVE_PATH.write_text("{}", encoding="utf-8")
    config.ACTIVITY_LOG.write_text("old line\n", encoding="utf-8")


def test_clear_run_files(tmp_path):
    _make_stale_files()
    beats.clear_run_files()
    assert not beats.LAST_TRACE_PATH.exists() and not beats.EVAL_LIVE_PATH.exists()
    assert config.ACTIVITY_LOG.read_text(encoding="utf-8") == ""
    beats.clear_run_files()  # missing files are fine


def test_cli_reset_clears_run_files(tmp_path, monkeypatch):
    import demo
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "cli.db")
    _make_stale_files()
    assert demo.main(["reset"]) == 0
    assert not beats.LAST_TRACE_PATH.exists() and not beats.EVAL_LIVE_PATH.exists()
    assert config.ACTIVITY_LOG.read_text(encoding="utf-8") == ""


def test_cli_beat_no_background_eval_and_record_header(tmp_path, monkeypatch):
    import demo
    seen = {}

    def fake_run_beat(n, **kw):
        seen.update(kw)
        return beats.BeatResult("Beat 1", "x", "BODY", 0.0)
    monkeypatch.setattr(beats, "run_beat", fake_run_beat)
    monkeypatch.setattr(demo.llm, "get_client", lambda: FakeClient())
    assert demo.main(["beat", "1", "--record"]) == 0
    assert seen["background_eval"] is False and seen["approve"] == "approved"
    text = (tmp_path / "transcripts" / "beat1.md").read_text(encoding="utf-8")
    assert text.splitlines()[0] == "Recorded via CLI — drafts auto-approved" and "BODY" in text


def test_workflow_beat_runs_fixed_steps(tmp_path, tmp_db):
    c = FakeClient([text_response(f"Subject: Hello {i}\nDear customer, ...") for i in range(3)])
    r, out = _run(4, c, tmp_path / "test_crm.db", approve="approved")
    sent = [e for e in db.list_outbox(tmp_db) if e["status"] == "sent"]
    assert len(c.calls) == 3                                   # the model only writes 3 emails
    assert all("tools" not in kw or not kw["tools"] for _, kw in c.calls)  # and never gets a tool
    assert {t["lead_id"] for t in db.list_tasks(tmp_db)} == {"L-005", "L-009", "L-002"}
    assert len(sent) == 3 and sent[0]["subject"] == "Hello 0"
    assert any(o.startswith("Step 1 (code)") for o in out) and "workflow" in r.label


def test_workflow_beat_rejected_draft_not_sent(tmp_path, tmp_db):
    c = FakeClient([text_response("No subject line here") for _ in range(3)])
    _run(4, c, tmp_path / "test_crm.db", approve="rejected")
    rows = db.list_outbox(tmp_db)
    assert len(rows) == 3 and all(e["status"] == "rejected" for e in rows)
    assert rows[0]["subject"] == "Follow-up from RK Solutions"


def test_workflow_beat_api_error_rejects_pending(tmp_path, tmp_db):
    (tmp_path / "transcripts" / "beat4.md").write_text("REC4", encoding="utf-8")
    c = FakeClient([text_response("Subject: A\nbody"), llm.DemoAPIError("down")])
    r, _ = _run(4, c, tmp_path / "test_crm.db", approve="approved")
    assert "API unavailable" in r.output_md and "REC4" in r.output_md
    assert all(e["status"] != "pending" for e in db.list_outbox(tmp_db))
