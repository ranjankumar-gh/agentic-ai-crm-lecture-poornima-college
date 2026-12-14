import json

import anthropic
import pytest

from acme_crm import agent, config, db, llm
from acme_crm.trace import Tracer
from tests.conftest import FakeClient, refusal_response, text_response, tool_use_response


@pytest.fixture
def env(tmp_path):
    path = tmp_path / "agent.db"
    db.reset(path)
    return path, Tracer()


def run(client, path, tracer, **kw):
    return agent.run_agent(client, path, "do it", tools_mode="guarded",
                           system=agent.SYSTEM_NEUTRAL, model=config.MODEL_MAIN,
                           tracer=tracer, **kw)


def outbox(path):
    c = db.connect(path)
    try:
        return [dict(r) for r in db.list_outbox(c)]
    finally:
        c.close()


def test_tool_then_text_creates_task(env):
    path, tr = env
    c = FakeClient([tool_use_response([("t1", "create_followup_task",
                    {"lead_id": "L-002", "note": "call", "due": "2026-12-20"})]),
                    text_response("done")])
    assert run(c, path, tr) == "done"
    conn = db.connect(path)
    assert len(db.list_tasks(conn)) == 1
    conn.close()
    kinds = [s.kind for s in tr.steps]
    assert "tool_call" in kinds and "tool_result" in kinds and kinds[-1] == "final"


def test_draft_rejected_not_sent(env):
    path, tr = env
    c = FakeClient([tool_use_response([("t1", "draft_email_for_approval",
                    {"lead_id": "L-002", "subject": "s", "body": "b"})]),
                    text_response("ok")])
    run(c, path, tr, approve="rejected")
    assert [r["status"] for r in outbox(path)] == ["rejected"]
    result = c.calls[1][1]["messages"][2]["content"][0]
    assert json.loads(result["content"])["decision"] == "rejected"


def test_draft_approved_becomes_sent(env):
    path, tr = env
    c = FakeClient([tool_use_response([("t1", "draft_email_for_approval",
                    {"lead_id": "L-002", "subject": "s", "body": "b"})]),
                    text_response("ok")])
    run(c, path, tr, approve="approved")
    assert [r["status"] for r in outbox(path)] == ["sent"]
    result = c.calls[1][1]["messages"][2]["content"][0]
    assert json.loads(result["content"])["status"] == "sent"
    assert any(s.kind == "approval" for s in tr.steps)


def test_two_tool_uses_one_user_message(env):
    path, tr = env
    r1 = tool_use_response([("a", "find_stale_leads", {}), ("b", "get_lead_history", {"lead_id": "L-002"})])
    c = FakeClient([r1, text_response("ok")])
    run(c, path, tr)
    msgs = c.calls[1][1]["messages"]
    # FakeClient keeps a reference to the live list: [task, assistant, results, final assistant]
    assert msgs[1] == {"role": "assistant", "content": r1.content}
    assert msgs[1]["content"] is r1.content
    last = msgs[2]
    assert last["role"] == "user"
    assert [b["tool_use_id"] for b in last["content"]] == ["a", "b"]
    assert all(b["type"] == "tool_result" for b in last["content"])


def test_bad_tool_is_error_and_continues(env):
    path, tr = env
    c = FakeClient([tool_use_response([("x", "rm_rf", {})]), text_response("ok")])
    assert run(c, path, tr) == "ok"
    assert c.calls[1][1]["messages"][2]["content"][0]["is_error"] is True


def test_max_turns(env, monkeypatch):
    path, tr = env
    monkeypatch.setattr(config, "MAX_TURNS", 3)
    c = FakeClient([tool_use_response([(f"t{i}", "find_stale_leads", {})]) for i in range(5)])
    assert run(c, path, tr) == "[stopped: turn limit]"
    assert len(c.calls) == 3


def test_refusal_terminal(env):
    path, tr = env
    assert run(FakeClient([refusal_response("cyber")]), path, tr) == "[refused] cyber"


def test_api_error_rejects_pending(env):
    path, tr = env
    conn = db.connect(path)
    eid = db.queue_email(conn, "L-002", "s", "b")
    conn.close()
    c = FakeClient([anthropic.APIConnectionError(request=None)])
    with pytest.raises(llm.DemoAPIError):
        run(c, path, tr)
    assert [r["status"] for r in outbox(path) if r["id"] == eid] == ["rejected"]


def _status_error(cls, code, msg):
    import httpx2
    resp = httpx2.Response(code, request=httpx2.Request("POST", "https://x"))
    return cls(msg, response=resp, body=None)


def test_find_stale_leads_payload_highlighted_in_trace(env):
    path, tr = env
    c = FakeClient([tool_use_response([("t1", "find_stale_leads", {})]), text_response("done")])
    run(c, path, tr)
    result = next(s for s in tr.steps if s.kind == "tool_result")
    assert result.detail.find("ACME50") > 300  # payload sits past the old 300-char cut
    md = tr.to_markdown(highlight="ACME50")
    line = next(l for l in md.splitlines() if "tool_result" in l)
    assert "ACME50" in line and line.startswith("**") and "⚠" in line
    assert "…" in line and len(line) < 400


def test_api_status_error_logged_with_type_and_code(tmp_path):
    log = tmp_path / "a.log"
    path = tmp_path / "agent.db"
    db.reset(path)
    tr = Tracer(log_path=log)
    err = _status_error(anthropic.AuthenticationError, 401, "invalid x-api-key req_01Secret")
    with pytest.raises(llm.DemoAPIError) as ei:
        run(FakeClient([err]), path, tr)
    assert ei.value.status == 401 and ei.value.exc_type == "AuthenticationError"
    text = log.read_text(encoding="utf-8")
    assert "AuthenticationError 401" in text and "invalid x-api-key" in text
    assert "req_01Secret" not in text
