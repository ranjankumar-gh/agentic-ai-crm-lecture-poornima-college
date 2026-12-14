"""Step trace: tokens, cost, fallback visibility, human-readable log."""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import config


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

    def log(self, line: str) -> None:
        """Log-only line (not a Step, so cost is never double counted)."""
        if self.log_path:
            stamp = datetime.now().strftime("%H:%M:%S")
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(f"{stamp} {line}\n")

    def add(self, step: Step) -> None:
        self.steps.append(step)
        self.log(self._line(step))

    @staticmethod
    def _line(s: Step) -> str:
        extra = ""
        if s.model:
            extra = f" [{s.model}{' FALLBACK' if s.fallback else ''}, {s.input_tokens}in/{s.output_tokens}out]"
        return f"{s.kind}: {s.detail}{extra}"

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
            line = f"{i}. {self._line(s)}"
            if highlight and highlight in s.detail:
                line = f"**{line}**  ⚠ {highlight}"
            out.append(line)
        return "\n".join(out) + "\n"

    def save(self, path) -> None:
        Path(path).write_text(self.to_markdown(), encoding="utf-8")
