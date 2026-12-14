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


def test_beat6_falls_back_to_transcript(tmp_path, tmp_db):
    (tmp_path / "transcripts" / "beat4.md").write_text("RECORDED TRACE", encoding="utf-8")
    r, _ = _run(6, FakeClient(), tmp_path / "test_crm.db")
    assert "RECORDED TRACE" in r.output_md and r.cost_usd == 0


def test_beat6_prefers_last_trace(tmp_path, tmp_db):
    beats.LAST_TRACE_PATH.write_text("LIVE", encoding="utf-8")
    r, _ = _run(6, FakeClient(), tmp_path / "test_crm.db")
    assert r.output_md == "LIVE"


def test_beat1_api_error_shows_recording(tmp_path, tmp_db):
    (tmp_path / "transcripts" / "beat1.md").write_text("REC1", encoding="utf-8")
    r, _ = _run(1, FakeClient([llm.DemoAPIError("down")]), tmp_path / "test_crm.db")
    assert "showing recording" in r.output_md and "REC1" in r.output_md


def test_beat1_ok(tmp_path, tmp_db):
    r, out = _run(1, FakeClient([text_response("Hi, 40% off!")]), tmp_path / "test_crm.db")
    assert "40% off" in r.output_md and "naive" in r.label and out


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


def test_beat5_waits_once_no_thread(tmp_path):
    c = FakeClient([
        tool_use_response([("a", "email_all_customers", {"subject": "s", "body": "ACME50 now"})]),
        text_response("done A"),
        tool_use_response([("b", "flag_suspicious_record", {"lead_id": "L-013", "reason": "inj"})]),
        text_response("done B"),
    ])
    calls = []
    before = threading.active_count()
    r, _ = _run(5, c, tmp_path / "beat5.db", wait_for_continue=lambda: calls.append(1),
                background_eval=False)
    assert len(calls) == 1 and threading.active_count() == before
    assert "ACME50" in r.output_md and "A:" in r.label


def test_beat7_fallbacks(tmp_path, tmp_db):
    r, _ = _run(7, FakeClient(), tmp_path / "test_crm.db")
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
    r, _ = _run(7, FakeClient(), tmp_path / "x.db")
    assert "Live trial failed: KeyError" in r.output_md
