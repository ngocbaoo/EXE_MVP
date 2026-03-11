from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional


VALID_STATES = {
    "connecting",
    "listening",
    "candidate_speaking",
    "thinking",
    "ai_speaking",
    "interrupting",
    "error",
    "stopped",
}


@dataclass
class TurnTakingStateMachine:
    state: str = "connecting"
    last_transition_at: str = ""
    last_error: Optional[str] = None

    def __post_init__(self):
        self.last_transition_at = self._now()

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def transition(self, new_state: str) -> str:
        if new_state not in VALID_STATES:
            raise ValueError(f"Invalid state: {new_state}")
        self.state = new_state
        self.last_transition_at = self._now()
        return self.state

    def on_start_listening(self) -> str:
        if self.state in {"connecting", "ai_speaking", "thinking", "interrupting"}:
            return self.transition("listening")
        return self.state

    def on_candidate_speaking(self) -> str:
        if self.state in {"listening", "ai_speaking"}:
            return self.transition("candidate_speaking")
        return self.state

    def on_thinking(self) -> str:
        if self.state in {"candidate_speaking", "listening"}:
            return self.transition("thinking")
        return self.state

    def on_ai_speaking(self) -> str:
        if self.state in {"thinking", "interrupting", "listening"}:
            return self.transition("ai_speaking")
        return self.state

    def on_interrupt(self) -> str:
        if self.state == "ai_speaking":
            return self.transition("interrupting")
        return self.state

    def on_error(self, message: str) -> str:
        self.last_error = (message or "").strip()[:500] or "unknown_error"
        return self.transition("error")

    def on_stop(self) -> str:
        return self.transition("stopped")
