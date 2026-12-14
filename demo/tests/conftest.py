import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from acme_crm import db


@pytest.fixture
def tmp_db(tmp_path):
    path = tmp_path / "test_crm.db"
    db.reset(path)
    conn = db.connect(path)
    yield conn
    conn.close()


# ---- Fake Anthropic client (reused by later tasks) ----
from types import SimpleNamespace as _NS


def text_response(text, model="claude-sonnet-5-5", input_tokens=10, output_tokens=5):
    return _NS(content=[_NS(type="text", text=text)], stop_reason="end_turn",
               stop_details=None, model=model,
               usage=_NS(input_tokens=input_tokens, output_tokens=output_tokens))


def tool_use_response(calls, model="claude-sonnet-5-5", input_tokens=10, output_tokens=5):
    """calls: list of (id, name, input_dict)."""
    blocks = [_NS(type="tool_use", id=i, name=n, input=inp) for i, n, inp in calls]
    return _NS(content=blocks, stop_reason="tool_use", stop_details=None, model=model,
               usage=_NS(input_tokens=input_tokens, output_tokens=output_tokens))


def refusal_response(category="cyber", model="claude-sonnet-5-5"):
    return _NS(content=[], stop_reason="refusal",
               stop_details=_NS(category=category), model=model,
               usage=_NS(input_tokens=10, output_tokens=0))


class FakeClient:
    """FakeClient(responses=[...]): each create() pops the next scripted item;
    an Exception instance is raised instead. .calls is a list of (endpoint, kwargs)
    with endpoint "messages" or "beta.messages"."""

    def __init__(self, responses=()):
        self.responses = list(responses)
        self.calls = []
        self.messages = _NS(create=lambda **kw: self._create("messages", kw))
        self.beta = _NS(messages=_NS(create=lambda **kw: self._create("beta.messages", kw)))

    def _create(self, endpoint, kwargs):
        self.calls.append((endpoint, kwargs))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def fake_client():
    return FakeClient
