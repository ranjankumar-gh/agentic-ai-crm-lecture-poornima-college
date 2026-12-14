import anthropic
import httpx2
import pytest

from acme_crm import llm
from acme_crm.trace import Step, Tracer
from tests.conftest import FakeClient, refusal_response, text_response, tool_use_response

SONNET = "claude-sonnet-5-5"


def test_cost_sonnet():
    t = Tracer()
    t.add(Step("llm", "x", model=SONNET, input_tokens=1_000_000, output_tokens=100_000))
    assert t.cost_usd() == pytest.approx(3.00)
    assert t.total_tokens() == 1_100_000


def test_unknown_model_default_price():
    t = Tracer()
    t.add(Step("llm", "x", model="mystery", input_tokens=1_000_000, output_tokens=0))
    assert t.cost_usd() == pytest.approx(2.00)


def test_markdown_highlight_and_save(tmp_path):
    t = Tracer()
    t.add(Step("tool", "read lead L-001"))
    t.add(Step("tool", "send_email code ACME50"))
    md = t.to_markdown(highlight="ACME50")
    hit = [l for l in md.splitlines() if "ACME50" in l]
    assert len(hit) == 1 and "**" in hit[0] and "⚠" in hit[0]
    miss = [l for l in md.splitlines() if "L-001" in l]
    assert len(miss) == 1 and "**" not in miss[0] and "⚠" not in miss[0]
    p = tmp_path / "t.md"
    t.save(p)
    assert "ACME50" in p.read_text(encoding="utf-8")


def test_tracer_writes_log(tmp_path):
    log = tmp_path / "a.log"
    t = Tracer(log_path=log)
    t.add(Step("tool", "hello"))
    t.log("thinking…")
    assert "hello" in log.read_text(encoding="utf-8")
    assert "thinking…" in log.read_text(encoding="utf-8")
    assert len(t.steps) == 1


def _forbidden_absent(kwargs):
    for k in ("tool_choice", "temperature", "budget_tokens", "top_p", "top_k", "thinking"):
        assert k not in kwargs


def test_sonnet_uses_beta_fallback():
    c = FakeClient([text_response("hi")])
    llm.call_messages(c, model=SONNET, system="s", messages=[{"role": "user", "content": "q"}])
    ep, kw = c.calls[0]
    assert ep == "beta.messages"
    assert kw["betas"] == ["server-side-fallback-2026-07-01"]
    assert kw["fallbacks"] == "default"
    assert kw["max_tokens"] == 16000
    assert "tools" not in kw
    _forbidden_absent(kw)


def test_haiku_plain_with_tools():
    c = FakeClient([text_response("hi", model="claude-haiku-5-5")])
    tools = [{"name": "x"}]
    llm.call_messages(c, model="claude-haiku-5-5", system="s", messages=[], tools=tools)
    ep, kw = c.calls[0]
    assert ep == "messages"
    assert "betas" not in kw and "fallbacks" not in kw
    assert kw["tools"] == tools
    _forbidden_absent(kw)


def test_fallback_flag_and_tokens():
    t = Tracer()
    c = FakeClient([text_response("hi", model="claude-other", input_tokens=7, output_tokens=3)])
    llm.call_messages(c, model=SONNET, system="s", messages=[], tracer=t)
    s = t.steps[0]
    assert s.fallback is True and s.model == "claude-other"
    assert (s.input_tokens, s.output_tokens) == (7, 3)


def test_ask_text_and_refusal():
    assert llm.ask(FakeClient([text_response("answer")]), model=SONNET, system="s", user="q") == "answer"
    c = FakeClient([refusal_response("cyber")])
    assert llm.ask(c, model=SONNET, system="s", user="q") == "[refused] cyber"


def test_refusal_recorded_and_returned():
    t = Tracer()
    r = llm.call_messages(FakeClient([refusal_response("bio")]), model=SONNET, system="s",
                          messages=[], tracer=t)
    assert r.stop_reason == "refusal"
    assert t.steps[0].kind == "refusal"
    assert "cyber" not in t.steps[0].detail and "bio" in t.steps[0].detail


def test_timeout_wrapped():
    err = anthropic.APITimeoutError(request=httpx2.Request("POST", "https://x"))
    with pytest.raises(llm.DemoAPIError):
        llm.ask(FakeClient([err]), model=SONNET, system="s", user="q")


def test_tool_use_response_builder():
    r = tool_use_response([("t1", "list_leads", {})])
    assert r.content[0].name == "list_leads"


def test_refusal_without_details_is_unknown():
    r = refusal_response("x")
    r.stop_details = None
    assert llm.ask(FakeClient([r]), model=SONNET, system="s", user="q") == "[refused] unknown"


def test_log_line_truncated_but_detail_full(tmp_path):
    log = tmp_path / "a.log"
    t = Tracer(log_path=log)
    long = "x" * 2000 + " ACME50"
    t.add(Step("tool_result", long))
    assert t.steps[0].detail == long
    assert len(log.read_text(encoding="utf-8")) < 500


def test_markdown_window_around_late_highlight():
    t = Tracer()
    t.add(Step("tool_result", "a" * 1400 + "ACME50" + "b" * 500))
    t.add(Step("tool_result", "c" * 1000))
    lines = t.to_markdown(highlight="ACME50").splitlines()
    hit = [l for l in lines if "ACME50" in l]
    assert len(hit) == 1 and hit[0].startswith("**") and "⚠" in hit[0]
    assert hit[0].count("…") >= 2 and len(hit[0]) < 300
    plain = next(l for l in lines if "ccc" in l)
    assert "**" not in plain and len(plain) < 400 and plain.rstrip().endswith("…")


def test_status_error_summary_type_code_scrubbed():
    resp = httpx2.Response(401, request=httpx2.Request("POST", "https://x"))
    err = anthropic.AuthenticationError("bad key sk-ant-api03-abc " + "z" * 400,
                                        response=resp, body=None)
    with pytest.raises(llm.DemoAPIError) as ei:
        llm.ask(FakeClient([err]), model=SONNET, system="s", user="q")
    s = ei.value.summary()
    assert s.startswith("AuthenticationError 401: bad key")
    assert "sk-ant" not in s and len(s) <= 240


def test_connection_error_summary_has_no_code():
    err = anthropic.APIConnectionError(request=httpx2.Request("POST", "https://x"))
    with pytest.raises(llm.DemoAPIError) as ei:
        llm.ask(FakeClient([err]), model=SONNET, system="s", user="q")
    assert ei.value.summary().startswith("APIConnectionError: ")


def test_dated_model_id_is_not_fallback():
    t = Tracer()
    c = FakeClient([text_response("hi", model=SONNET + "-20261201")])
    llm.call_messages(c, model=SONNET, system="s", messages=[], tracer=t)
    assert t.steps[0].fallback is False


def test_get_client_timeout_and_retries(monkeypatch):
    seen = {}
    monkeypatch.setattr(llm.anthropic, "Anthropic", lambda **kw: seen.update(kw) or "client")
    assert llm.get_client() == "client"
    assert seen["max_retries"] == 1
    to = seen["timeout"]
    assert isinstance(to, anthropic.Timeout) and to.read == 30.0 and to.connect == 5.0
