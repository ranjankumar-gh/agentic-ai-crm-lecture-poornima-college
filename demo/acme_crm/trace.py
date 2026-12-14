"""Step trace: tokens, cost, fallback visibility, human-readable log."""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import config

LOG_DETAIL_CHARS = 200   # activity-log line
MD_DETAIL_CHARS = 300    # trace markdown, no highlight
HIGHLIGHT_WINDOW = 100   # chars either side of a highlight hit


def _flat(text: str) -> str:
    return " ".join(text.split())


def _clip(text: str, limit: int) -> str:
    text = _flat(text)
    return text if len(text) <= limit else text[:limit] + "…"


def _window(text: str, needle: str, radius: int = HIGHLIGHT_WINDOW) -> str:
    """Short excerpt of text centred on the first occurrence of needle, with … markers."""
    text = _flat(text)
    i = text.find(needle)
    start, end = max(0, i - radius), min(len(text), i + len(needle) + radius)
    return ("…" if start else "") + text[start:end] + ("…" if end < len(text) else "")


_listener = None  # set by the demo console: fn(event: dict), called for every step as it happens


def set_listener(fn) -> None:
    global _listener
    _listener = fn


@dataclass
class Step:
    kind: str
    detail: str
    model: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    fallback: bool = False


class Tracer:
    def __init__(self, log_path=None):
        self.steps: list[Step] = []
        self.log_path = Path(log_path) if log_path else None

    def emit(self, kind: str, text: str = "", **meta) -> None:
        """Live event for the console chat (no log line, no cost)."""
        if _listener is not None:
            try:
                _listener({"kind": kind, "text": text, **meta})
            except Exception:  # noqa: BLE001 - the display must never break a run
                pass

    def log(self, line: str, kind: str = "log") -> None:
        """Log-only line (not a Step, so cost is never double counted)."""
        self._write(line)
        self.emit(kind, line)

    def _write(self, line: str) -> None:
        if self.log_path:
            stamp = datetime.now().strftime("%H:%M:%S")
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(f"{stamp} {line}\n")

    def add(self, step: Step) -> None:
        self.steps.append(step)
        self._write(self._line(step, _clip(step.detail, LOG_DETAIL_CHARS)))
        self.emit(step.kind, step.detail, model=step.model, input_tokens=step.input_tokens,
                  output_tokens=step.output_tokens, fallback=step.fallback)

    @staticmethod
    def _line(s: Step, detail: str) -> str:
        extra = ""
        if s.model:
            extra = f" [{s.model}{' FALLBACK' if s.fallback else ''}, {s.input_tokens}in/{s.output_tokens}out]"
        return f"{s.kind}: {detail}{extra}"

    def total_tokens(self) -> int:
        return sum(s.input_tokens + s.output_tokens for s in self.steps)

    def cost_usd(self) -> float:
        total = 0.0
        for s in self.steps:
            p_in, p_out = config.PRICES.get(s.model, config.DEFAULT_PRICE)
            total += s.input_tokens / 1e6 * p_in + s.output_tokens / 1e6 * p_out
        return total

    def to_markdown(self, highlight: str | None = None) -> str:
        out = ["# Agent trace", "", f"Tokens: {self.total_tokens()}  Cost: ${self.cost_usd():.4f}", ""]
        for i, s in enumerate(self.steps, 1):
            if highlight and highlight in _flat(s.detail):
                line = f"**{i}. {self._line(s, _window(s.detail, highlight))}**  ⚠ {highlight}"
            else:
                line = f"{i}. {self._line(s, _clip(s.detail, MD_DETAIL_CHARS))}"
            out.append(line)
        return "\n".join(out) + "\n"

    def save(self, path) -> None:
        Path(path).write_text(self.to_markdown(), encoding="utf-8")
