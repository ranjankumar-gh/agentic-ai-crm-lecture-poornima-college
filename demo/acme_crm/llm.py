"""Thin Anthropic wrapper: Sonnet via beta server-side fallback, others plain."""
import os
import re
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from . import config
from .trace import Step

BETA = "server-side-fallback-2026-07-01"
MAX_TOKENS = 16000


_WIN_PATH = re.compile(r"""[A-Za-z]:[\\/](?:[^\\/\r\n"'<>|]+[\\/])*[^\\/\s"'<>|]*""")
_UNIX_PATH = re.compile(r"""(?<![\w.])/(?:home|Users|root|tmp|var)/(?:[^/\r\n"'<>|]+/)*[^/\s"'<>|]*""")


def _known_prefixes() -> list[str]:
    vals = {str(Path.home()), os.environ.get("USERPROFILE") or "", str(config.BASE_DIR)}
    out = set()
    for v in vals:
        if v:
            out.update({v, v.replace("\\", "/"), v.replace("/", "\\")})
    return sorted(out, key=len, reverse=True)


def scrub(text: str) -> str:
    """Remove local paths, request ids and API keys before text is shown or saved."""
    for v in _known_prefixes():
        text = re.sub(re.escape(v), "<path>", text, flags=re.IGNORECASE)
    text = _WIN_PATH.sub("<path>", text)
    text = _UNIX_PATH.sub("<path>", text)
    text = re.sub(r"req_[A-Za-z0-9]+", "<request-id>", text)
    return re.sub(r"sk-ant-[\w-]+", "<key>", text)


class DemoAPIError(Exception):
    """API call failed. Keeps the underlying exception type and HTTP status for the presenter."""

    def __init__(self, message: str = "", *, exc_type: str | None = None, status: int | None = None):
        super().__init__(message)
        self.exc_type = exc_type or type(self).__name__
        self.status = status

    def summary(self, limit: int = 200) -> str:
        """E.g. 'AuthenticationError 401: invalid x-api-key' (message scrubbed, <= limit chars)."""
        msg = " ".join(scrub(str(self)).split())
        if len(msg) > limit:
            msg = msg[:limit - 1] + "…"
        head = self.exc_type + (f" {self.status}" if self.status else "")
        return f"{head}: {msg}" if msg else head


def get_client():
    load_dotenv(config.BASE_DIR / ".env")
    return anthropic.Anthropic(timeout=anthropic.Timeout(30.0, connect=5.0), max_retries=1)


def _refusal_category(response) -> str:
    details = getattr(response, "stop_details", None)
    return getattr(details, "category", None) or "unknown"


def call_messages(client, *, model, system, messages, tools=None, tracer=None):
    kwargs = dict(model=model, system=system, messages=messages, max_tokens=MAX_TOKENS)
    if tools:
        kwargs["tools"] = tools
    if tracer:
        tracer.log("thinking…", kind="thinking")
    try:
        if model.startswith("claude-sonnet"):
            response = client.beta.messages.create(betas=[BETA], fallbacks="default", **kwargs)
        else:
            response = client.messages.create(**kwargs)
    except (anthropic.APIConnectionError, anthropic.APITimeoutError, anthropic.APIStatusError) as e:
        raise DemoAPIError(str(e), exc_type=type(e).__name__,
                           status=getattr(e, "status_code", None)) from e
    if tracer:
        refused = response.stop_reason == "refusal"
        kind = "refusal" if refused else "llm"
        detail = f"refused: {_refusal_category(response)}" if refused else f"llm call ({response.stop_reason})"
        tracer.add(Step(kind, detail, model=response.model,
                        input_tokens=response.usage.input_tokens,
                        output_tokens=response.usage.output_tokens,
                        fallback=not response.model.startswith(model)))
    return response


def ask(client, *, model, system, user, tracer=None) -> str:
    response = call_messages(client, model=model, system=system,
                             messages=[{"role": "user", "content": user}], tracer=tracer)
    if response.stop_reason == "refusal":
        return f"[refused] {_refusal_category(response)}"
    text = "".join(b.text for b in response.content if b.type == "text")
    if tracer:
        tracer.emit("reply", text)
    return text
