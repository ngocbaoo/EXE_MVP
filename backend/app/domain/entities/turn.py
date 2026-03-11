from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class Turn:
    id: str
    session_id: str
    turn_index: int
    question_text: str
    answer_transcript: Optional[str] = None
    assistant_text: Optional[str] = None
    intent: Optional[str] = None
    focus: Optional[str] = None
    topic_id: Optional[str] = None
    stage: Optional[str] = None
    question_type: Optional[str] = None
    evidence_tags: list[str] = field(default_factory=list)
    depth_score: float = 0.0
    depth_tags: list[str] = field(default_factory=list)
    stt_quality: Optional[str] = None
    stt_confidence: Optional[float] = None
    planner_decision: Optional[dict[str, Any]] = None
    llm_decision: Optional[dict[str, Any]] = None
    user_audio_path: Optional[str] = None
    tts_audio_path: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
