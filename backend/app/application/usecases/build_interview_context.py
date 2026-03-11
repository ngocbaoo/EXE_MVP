import json
from pathlib import Path
from typing import Any, Dict, List

from app.core.role_mapping import detect_role_family
from app.domain.entities.session import Session
from app.domain.entities.turn import Turn
from app.schemas.interview import InterviewNextTurnRequest


class BuildInterviewContextUseCase:
    def __init__(self, data_dir: Path | None = None):
        self.data_dir = data_dir or (Path(__file__).resolve().parents[2] / "data")
        self.role_kb = self._load_json(self.data_dir / "role_kb.json")
        self.market_insights = self._load_json(self.data_dir / "market_insights.json")

    def _load_json(self, path: Path) -> Dict[str, Any]:
        if not path.exists():
            return {}
        with open(path, "r", encoding="utf-8-sig") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}

    def _recent_turns(self, turns: List[Turn], limit: int = 4) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        for turn in turns[-limit:]:
            items.append(
                {
                    "turn_index": turn.turn_index,
                    "question_text": turn.question_text,
                    "answer_transcript": turn.answer_transcript,
                    "assistant_text": turn.assistant_text,
                    "intent": turn.intent,
                    "focus": turn.focus,
                    "topic_id": turn.topic_id,
                    "stage": turn.stage,
                    "question_type": turn.question_type,
                    "evidence_tags": turn.evidence_tags,
                    "depth_score": turn.depth_score,
                    "depth_tags": turn.depth_tags,
                }
            )
        return items

    def _older_summary(self, turns: List[Turn], keep_latest: int = 4) -> List[str]:
        if len(turns) <= keep_latest:
            return []
        summary: List[str] = []
        for turn in turns[:-keep_latest]:
            answer = (turn.answer_transcript or "").strip()
            question = (turn.question_text or "").strip()
            if not answer and not question:
                continue
            summary.append(f"Turn {turn.turn_index}: Q={question[:100]} | A={answer[:120]}")
        return summary[-6:]

    def build(
        self,
        *,
        session: Session,
        turns: List[Turn],
        payload: InterviewNextTurnRequest,
        plan: Dict[str, Any],
        user_intent: str,
        detected_issues: List[str],
    ) -> Dict[str, Any]:
        role_key = detect_role_family(session.role or "")
        role_knowledge = self.role_kb.get("roles", {}).get(role_key, {})
        evidence_unit = "project"
        if isinstance(role_knowledge, dict):
            unit_value = role_knowledge.get("evidence_unit")
            if isinstance(unit_value, str) and unit_value.strip():
                evidence_unit = unit_value.strip().lower()

        plan_summary = {
            "stage": plan.get("stage"),
            "question_type": plan.get("question_type"),
            "topic_id": plan.get("topic_id"),
            "focus_area": plan.get("focus_area"),
            "coverage_ratio": plan.get("coverage_ratio"),
            "evidence_unit": evidence_unit,
        }

        return {
            "session": {
                "session_id": session.id,
                "role": session.role,
                "level": session.level,
                "language": session.language,
                "current_turn": session.current_turn,
                "max_turns": session.max_turns,
            },
            "cv_profile": session.cv_profile_json or {},
            "role_knowledge": role_knowledge,
            "evidence_unit": evidence_unit,
            "market_context": self.market_insights.get("market_trends", {}).get(role_key, []),
            "plan": plan,
            "planner_decision_summary": plan_summary,
            "user_intent": user_intent,
            "detected_issues": detected_issues,
            "stt_metadata": {
                "normalized_text": payload.transcript_text,
                "raw_text": payload.transcript_raw_text,
                "input_quality": payload.stt_input_quality,
                "provider": payload.stt_provider,
                "corrections_applied": payload.stt_corrections,
            },
            "current_turn_input": {
                "question": payload.current_question,
                "answer": payload.transcript_text,
            },
            "recent_turns": self._recent_turns(turns),
            "older_turns_summary": self._older_summary(turns),
        }

