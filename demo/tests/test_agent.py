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
