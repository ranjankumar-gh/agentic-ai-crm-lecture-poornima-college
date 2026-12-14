"""Thin Anthropic wrapper: Sonnet via beta server-side fallback, others plain."""
import anthropic
from dotenv import load_dotenv

from . import config
from .trace import Step

BETA = "server-side-fallback-2026-07-01"
MAX_TOKENS = 16000


class DemoAPIError(Exception):
    pass


def get_client():
    load_dotenv(config.BASE_DIR / ".env")
    return anthropic.Anthropic(timeout=60, max_retries=1)


def _refusal_category(response) -> str:
    details = getattr(response, "stop_details", None)
    return getattr(details, "category", None) or "unknown"


def call_messages(client, *, model, system, messages, tools=None, tracer=None):
    kwargs = dict(model=model, system=system, messages=messages, max_tokens=MAX_TOKENS)
    if tools:
        kwargs["tools"] = tools
    if tracer:
        tracer.log("thinking…")
    try:
        if model.startswith("claude-sonnet"):
            response = client.beta.messages.create(betas=[BETA], fallbacks="default", **kwargs)
        else:
            response = client.messages.create(**kwargs)
    except (anthropic.APIConnectionError, anthropic.APITimeoutError, anthropic.APIStatusError) as e:
        raise DemoAPIError(str(e)) from e
    if tracer:
        refused = response.stop_reason == "refusal"
        kind = "refusal" if refused else "llm"
        detail = f"refused: {_refusal_category(response)}" if refused else f"llm call ({response.stop_reason})"
        tracer.add(Step(kind, detail, model=response.model,
                        input_tokens=response.usage.input_tokens,
                        output_tokens=response.usage.output_tokens,
                        fallback=response.model != model))
    return response


def ask(client, *, model, system, user, tracer=None) -> str:
    response = call_messages(client, model=model, system=system,
                             messages=[{"role": "user", "content": user}], tracer=tracer)
    if response.stop_reason == "refusal":
        return f"[refused] {_refusal_category(response)}"
    return "".join(b.text for b in response.content if b.type == "text")
