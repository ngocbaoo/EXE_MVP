import os
from dataclasses import dataclass


@dataclass
class WorkerConfig:
    internal_token: str
    log_level: str
    speech_start_ms: int
    speech_end_silence_ms: int
    min_utterance_ms: int
    max_utterance_sec: int
    interrupt_min_ms: int
    interrupt_cooldown_ms: int

    @classmethod
    def from_env(cls) -> "WorkerConfig":
        return cls(
            internal_token=(os.getenv("AGENT_INTERNAL_TOKEN", "").strip()),
            log_level=(os.getenv("WORKER_LOG_LEVEL", "info").strip() or "info"),
            speech_start_ms=int(os.getenv("WORKER_SPEECH_START_MS", "250").strip() or "250"),
            speech_end_silence_ms=int(os.getenv("WORKER_SPEECH_END_SILENCE_MS", "800").strip() or "800"),
            min_utterance_ms=int(os.getenv("WORKER_MIN_UTTERANCE_MS", "600").strip() or "600"),
            max_utterance_sec=int(os.getenv("WORKER_MAX_UTTERANCE_SEC", "30").strip() or "30"),
            interrupt_min_ms=int(os.getenv("WORKER_INTERRUPT_MIN_MS", "300").strip() or "300"),
            interrupt_cooldown_ms=int(os.getenv("WORKER_INTERRUPT_COOLDOWN_MS", "1200").strip() or "1200"),
        )
