from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

class InterviewStartRequest(BaseModel):
    session_id: str

class InterviewStartResponse(BaseModel):
    session_status: str
    first_question: str

class InterviewNextTurnRequest(BaseModel):
    session_id: str
    turn_index: int
    current_question: str
    transcript_text: str
    transcript_raw_text: Optional[str] = None
    stt_input_quality: Optional[str] = None
    stt_confidence: Optional[float] = None
    stt_provider: Optional[str] = None
    stt_corrections: List[str] = Field(default_factory=list)

class InterviewNextTurnResponse(BaseModel):
    assistant_text: str
    intent: str
    focus: str
    is_completed: bool
    stage: Optional[str] = None
    question_type: Optional[str] = None
    topic_id: Optional[str] = None
    depth_score: Optional[float] = None
    evidence_tags: List[str] = Field(default_factory=list)
    depth_tags: List[str] = Field(default_factory=list)
    planner_decision: Optional[Dict[str, Any]] = None
    llm_decision: Optional[Dict[str, Any]] = None
    detected_issues: List[str] = Field(default_factory=list)
