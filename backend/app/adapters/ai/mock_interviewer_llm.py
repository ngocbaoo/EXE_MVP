from typing import Any, Dict

from app.ports.llm_service import InterviewLLMPort
from app.schemas.llm import InterviewerTurnResult


class MockInterviewLLM(InterviewLLMPort):
    def generate_next_turn(self, context: Dict[str, Any]) -> InterviewerTurnResult:
        turn_index = context.get("turn_index", 0)
        plan = context.get("plan", {})
        stage = plan.get("stage", "cv_probe")
        return InterviewerTurnResult(
            next_question_text=f"Cau hoi mau #{turn_index + 1}: Ban co the chia se sau hon ve kinh nghiem lien quan vi tri nay khong?",
            stage=stage,
            question_type="follow_up" if turn_index > 0 else "intro",
            focus_area=plan.get("focus_area", "role_fit"),
            topic_id_suggested=plan.get("topic_id"),
            evidence_tags_suggested=[],
            depth_tags_suggested=[],
            reasoning_tags=["mock"],
            detected_issues=[],
            should_end=False,
        )
