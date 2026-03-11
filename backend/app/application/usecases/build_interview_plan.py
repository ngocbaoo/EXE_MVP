from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from app.core.role_mapping import detect_role_family
from app.domain.entities.session import Session
from app.domain.entities.turn import Turn
from app.domain.rules import InterviewRules


class BuildInterviewPlanUseCase:
    STAGE_INTRO = "intro"
    STAGE_CV_PROBE = "cv_probe"
    STAGE_ROLE_EVAL = "role_eval"
    STAGE_CLOSING = "closing"

    _CLARIFICATION_INTENTS = {"ask_repeat", "too_short", "silence", "skip"}
    _CLARIFICATION_LABELS = {"ask_repeat", "too_short", "silence", "skip", "clarification"}
    _ANSWER_LABELS = {"answer", "follow_up"}

    _DEFAULT_AGENDA = [
        {"topic_id": "career_motivation", "name": "Career Motivation", "weight": 1, "depth_signals": ["HAS_PROJECT"]},
        {"topic_id": "project_depth", "name": "Project Depth", "weight": 2, "depth_signals": ["HAS_PROJECT", "HAS_RESULT"]},
        {"topic_id": "problem_solving", "name": "Problem Solving", "weight": 2, "depth_signals": ["HAS_TRADEOFF", "HAS_RESULT"]},
        {"topic_id": "communication", "name": "Communication", "weight": 1, "depth_signals": ["HAS_STAKEHOLDER", "HAS_REFLECTION"]},
    ]

    def __init__(self, data_dir: Path | None = None):
        self.data_dir = data_dir or (Path(__file__).resolve().parents[2] / "data")
        self.role_kb = self._load_json(self.data_dir / "role_kb.json")

    def _load_json(self, path: Path) -> Dict[str, Any]:
        if not path.exists():
            return {}
        with open(path, "r", encoding="utf-8-sig") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}

    def _dedup_preserve_order(self, values: List[str]) -> List[str]:
        result: List[str] = []
        seen: set[str] = set()
        for value in values:
            cleaned = (value or "").strip()
            if not cleaned:
                continue
            key = cleaned.lower()
            if key in seen:
                continue
            seen.add(key)
            result.append(cleaned)
        return result

    def _agenda(self, role: str, level: str) -> List[Dict[str, Any]]:
        role_family = detect_role_family(role or "")
        level_key = InterviewRules.normalize_level(level)
        levels = self.role_kb.get("roles", {}).get(role_family, {}).get("levels", {})
        level_entry = levels.get(level_key, {})
        agenda = level_entry.get("agenda", [])
        if isinstance(agenda, list) and agenda:
            return [item for item in agenda if isinstance(item, dict)]
        return list(self._DEFAULT_AGENDA)

    def _topic_weights(self, agenda: List[Dict[str, Any]]) -> Dict[str, float]:
        weights: Dict[str, float] = {}
        for item in agenda:
            topic_id = str(item.get("topic_id", "")).strip()
            if not topic_id:
                continue
            weight = item.get("weight", 1)
            weights[topic_id] = float(weight) if isinstance(weight, (int, float)) else 1.0
        return weights

    def _focus_counts(self, turns: List[Turn]) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for turn in turns:
            focus = (turn.focus or "").strip()
            if not focus:
                continue
            counts[focus] = counts.get(focus, 0) + 1
        return counts

    def _last_focus(self, turns: List[Turn]) -> str:
        for turn in reversed(turns):
            focus = (turn.focus or "").strip()
            if focus:
                return focus
        return ""

    def _same_focus_streak(self, turns: List[Turn], focus: str) -> int:
        if not focus:
            return 0
        streak = 0
        for turn in reversed(turns):
            if (turn.focus or "").strip() != focus:
                break
            streak += 1
        return streak

    def _clarification_rate(self, turns: List[Turn]) -> float:
        if not turns:
            return 0.0
        clarification_turns = 0
        for turn in turns:
            intent = (turn.intent or "").strip().lower()
            if intent in self._CLARIFICATION_LABELS:
                clarification_turns += 1
        return clarification_turns / max(1, len(turns))

    def _pending_clarification(self, turns: List[Turn]) -> bool:
        recent_turns = turns[-2:]
        if len(recent_turns) < 2:
            return False
        return all((turn.intent or "").strip().lower() in self._CLARIFICATION_LABELS for turn in recent_turns)

    def _build_topic_state(
        self,
        *,
        session: Session,
        turns: List[Turn],
        agenda: List[Dict[str, Any]],
    ) -> Dict[str, Dict[str, Any]]:
        topic_states: Dict[str, Dict[str, Any]] = {}
        for item in agenda:
            topic_id = str(item.get("topic_id", "")).strip()
            if not topic_id:
                continue
            threshold = InterviewRules.resolve_topic_threshold(
                role=session.role,
                level=session.level,
                topic_id=topic_id,
                role_kb=self.role_kb,
            )
            topic_states[topic_id] = {
                "topic_id": topic_id,
                "name": item.get("name", topic_id),
                "weight": float(item.get("weight", 1) if isinstance(item.get("weight"), (int, float)) else 1.0),
                "depth_signals": [str(signal).upper() for signal in item.get("depth_signals", []) if isinstance(signal, str)],
                "evidence_count": 0,
                "max_depth": 0.0,
                "covered": False,
                "thresholds": threshold,
            }

        agenda_topic_ids = set(topic_states.keys())
        for turn in turns:
            topic_id = (turn.topic_id or "").strip()
            if not topic_id or topic_id not in agenda_topic_ids:
                continue

            state = topic_states[topic_id]
            intent = (turn.intent or "").strip().lower()
            stt_quality = (turn.stt_quality or "").strip().lower()
            evidence_tags = {str(tag).upper() for tag in (turn.evidence_tags or [])}
            topic_signals = {str(signal).upper() for signal in state.get("depth_signals", [])}
            has_topic_evidence = bool(evidence_tags) if not topic_signals else bool(evidence_tags.intersection(topic_signals))
            if intent in self._ANSWER_LABELS and stt_quality != "low" and has_topic_evidence:
                state["evidence_count"] += 1
            state["max_depth"] = max(float(state["max_depth"]), float(turn.depth_score or 0.0))

        for state in topic_states.values():
            threshold = state["thresholds"]
            min_evidence_count = int(threshold.get("min_evidence_count", 1))
            depth_threshold = float(threshold.get("depth_threshold", 0.45))
            state["covered"] = bool(state["evidence_count"] >= min_evidence_count and state["max_depth"] >= depth_threshold)

        return topic_states

    def _coverage_ratio(self, topic_states: Dict[str, Dict[str, Any]]) -> float:
        if not topic_states:
            return 0.0
        total_weight = sum(float(state.get("weight", 1.0)) for state in topic_states.values())
        if total_weight <= 0:
            return 0.0
        covered_weight = sum(
            float(state.get("weight", 1.0))
            for state in topic_states.values()
            if bool(state.get("covered"))
        )
        return covered_weight / total_weight

    def _current_topic(self, turns: List[Turn], agenda: List[Dict[str, Any]]) -> str:
        agenda_ids = [str(item.get("topic_id", "")).strip() for item in agenda]
        agenda_set = {topic_id for topic_id in agenda_ids if topic_id}
        for turn in reversed(turns):
            topic_id = (turn.topic_id or "").strip()
            if topic_id and topic_id in agenda_set:
                return topic_id
        for topic_id in agenda_ids:
            if topic_id:
                return topic_id
        return "career_motivation"

    def _next_uncovered_topic(
        self,
        *,
        current_topic_id: str,
        agenda: List[Dict[str, Any]],
        topic_states: Dict[str, Dict[str, Any]],
    ) -> str:
        topic_ids = [str(item.get("topic_id", "")).strip() for item in agenda if str(item.get("topic_id", "")).strip()]
        if not topic_ids:
            return current_topic_id
        if current_topic_id and current_topic_id in topic_ids:
            index = topic_ids.index(current_topic_id)
            ordered = topic_ids[index + 1 :] + topic_ids[: index + 1]
        else:
            ordered = list(topic_ids)
        for topic_id in ordered:
            if not bool(topic_states.get(topic_id, {}).get("covered")):
                return topic_id
        return current_topic_id or ordered[0]

    def execute(
        self,
        *,
        session: Session,
        turns: List[Turn],
        user_intent: str,
    ) -> Dict[str, Any]:
        current_turn = max(0, session.current_turn)
        max_turns = max(1, session.max_turns)
        agenda = self._agenda(session.role, session.level)
        topic_states = self._build_topic_state(session=session, turns=turns, agenda=agenda)
        coverage_ratio = self._coverage_ratio(topic_states)
        clarification_rate = self._clarification_rate(turns)
        pending_clarification = self._pending_clarification(turns)

        level_profile = InterviewRules.resolve_level_profile(session.level)
        min_turns = int(level_profile.get("min_turns", 4))
        target_close_coverage = float(level_profile.get("target_close_coverage", 0.7))
        target_end_coverage = float(level_profile.get("target_end_coverage", 0.8))
        max_same_focus_streak = int(level_profile.get("max_same_focus_streak", 2))

        current_topic_id = self._current_topic(turns, agenda)
        current_state = topic_states.get(current_topic_id, {})
        current_topic_covered = bool(current_state.get("covered"))

        last_focus = self._last_focus(turns)
        same_focus_streak = self._same_focus_streak(turns, last_focus)
        focus_area = current_topic_id

        should_stay_current_topic = (
            user_intent in self._CLARIFICATION_INTENTS
            or not current_topic_covered
            or pending_clarification
            or same_focus_streak < max_same_focus_streak
        )

        next_topic_id = self._next_uncovered_topic(
            current_topic_id=current_topic_id,
            agenda=agenda,
            topic_states=topic_states,
        )
        topic_id = current_topic_id if should_stay_current_topic else next_topic_id
        should_change_topic = topic_id != current_topic_id

        enough_turns = current_turn + 1 >= min_turns
        near_hard_cap = current_turn + 1 >= max_turns - 1
        should_enter_closing = (
            (enough_turns and coverage_ratio >= target_close_coverage)
            or near_hard_cap
            or clarification_rate >= 0.35
        )

        if current_turn <= 0:
            stage = self.STAGE_INTRO
        elif should_enter_closing:
            stage = self.STAGE_CLOSING
            topic_id = "candidate_questions"
            focus_area = "candidate_questions"
        elif current_turn < 2 or coverage_ratio < 0.45:
            stage = self.STAGE_CV_PROBE
        else:
            stage = self.STAGE_ROLE_EVAL

        if user_intent in self._CLARIFICATION_INTENTS:
            question_type = "clarify"
        elif stage == self.STAGE_INTRO:
            question_type = "next_question"
        elif stage == self.STAGE_CLOSING:
            question_type = "closing"
        elif should_change_topic:
            question_type = "topic_transition"
        else:
            question_type = "follow_up"

        already_asked_candidate_questions = any(
            (turn.topic_id or "").strip() == "candidate_questions" for turn in turns
        )
        should_end = bool(
            current_turn + 1 >= max_turns
            or (
                stage == self.STAGE_CLOSING
                and coverage_ratio >= target_end_coverage
                and already_asked_candidate_questions
            )
        )

        return {
            "stage": stage,
            "question_type": question_type,
            "focus_area": focus_area,
            "topic_id": topic_id,
            "turn_budget_remaining": max(0, max_turns - current_turn),
            "should_end_recommended": should_end,
            "should_change_topic": should_change_topic,
            "coverage_ratio": round(coverage_ratio, 3),
            "clarification_rate": round(clarification_rate, 3),
            "current_topic_covered": current_topic_covered,
            "topic_states": topic_states,
            "agenda": agenda,
            "thresholds": {
                "min_turns": min_turns,
                "target_close_coverage": target_close_coverage,
                "target_end_coverage": target_end_coverage,
                "max_same_focus_streak": max_same_focus_streak,
            },
        }
