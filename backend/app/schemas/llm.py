from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class InterviewerTurnResult(BaseModel):
    next_question_text: str
    stage: str
    question_type: str
    focus_area: str
    topic_id_suggested: Optional[str] = None
    evidence_tags_suggested: List[str] = Field(default_factory=list)
    depth_tags_suggested: List[str] = Field(default_factory=list)
    reasoning_tags: List[str] = Field(default_factory=list)
    detected_issues: List[str] = Field(default_factory=list)
    should_end: bool = False
    should_end_reason: Optional[str] = None
    expected_answer_hint: Optional[str] = None
    micro_feedback: Optional[str] = None


class EvaluatorReportResult(BaseModel):
    overall_score: int = 0
    dimension_scores: Dict[str, int] = Field(default_factory=dict)
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    red_flags: List[str] = Field(default_factory=list)
    improvement_plan: List[str] = Field(default_factory=list)
    sample_better_answers: List[str] = Field(default_factory=list)
    final_summary: str = ""
