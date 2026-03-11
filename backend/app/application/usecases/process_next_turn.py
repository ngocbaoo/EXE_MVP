import uuid
from typing import Any, Dict, List

from fastapi import HTTPException

from app.application.usecases.build_interview_context import BuildInterviewContextUseCase
from app.application.usecases.build_interview_plan import BuildInterviewPlanUseCase
from app.core.evidence_extractor import extract_evidence_profile, suggest_topic_from_agenda
from app.core.guardrails import classify_utterance_intent, fallback_question, sanitize_question_text
from app.core.role_mapping import detect_role_family
from app.domain.entities.turn import Turn
from app.domain.enums import SessionStatus
from app.domain.rules import InterviewRules
from app.ports.llm_service import InterviewLLMPort
from app.ports.repositories import SessionRepositoryPort, TurnRepositoryPort
from app.schemas.interview import InterviewNextTurnRequest, InterviewNextTurnResponse
from app.schemas.llm import InterviewerTurnResult


class ProcessNextTurnUseCase:
    def __init__(
        self,
        session_repo: SessionRepositoryPort,
        turn_repo: TurnRepositoryPort,
        llm_service: InterviewLLMPort,
        build_plan_use_case: BuildInterviewPlanUseCase,
        build_context_use_case: BuildInterviewContextUseCase,
    ):
        self.session_repo = session_repo
        self.turn_repo = turn_repo
        self.llm_service = llm_service
        self.build_plan_use_case = build_plan_use_case
        self.build_context_use_case = build_context_use_case

    def _dedup_preserve_order(self, values: List[str]) -> List[str]:
        result: List[str] = []
        seen = set()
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

    def _safe_float(self, value: Any, default: float = 0.0) -> float:
        try:
            return float(value)
        except Exception:
            return default

    def _llm_depth_bonus(self, rule_depth_tags: List[str], llm_depth_tags: List[str]) -> float:
        rule_set = {tag.upper() for tag in rule_depth_tags}
        bonus_tags = [tag for tag in llm_depth_tags if tag.upper() not in rule_set]
        return min(0.2, 0.05 * len(bonus_tags))

    def _clamp_stage(self, planner_stage: str, llm_stage: str) -> str:
        if planner_stage == "closing" and llm_stage != "closing":
            return planner_stage
        return llm_stage or planner_stage

    def _resolve_topic_id(
        self,
        *,
        planner_topic_id: str,
        topic_id_rule: str | None,
        llm_topic_id: str | None,
        stage: str,
        allow_override: bool,
        agenda: List[Dict[str, Any]],
    ) -> str:
        if stage == "closing":
            return "candidate_questions"
        agenda_ids = {
            str(item.get("topic_id", "")).strip()
            for item in agenda
            if isinstance(item, dict) and str(item.get("topic_id", "")).strip()
        }

        def _first_valid(candidates: List[str | None]) -> str | None:
            for candidate in candidates:
                cleaned = (candidate or "").strip()
                if cleaned and cleaned in agenda_ids:
                    return cleaned
            return None

        if not allow_override:
            return _first_valid([planner_topic_id, topic_id_rule, llm_topic_id]) or planner_topic_id

        for candidate in [llm_topic_id, topic_id_rule, planner_topic_id]:
            cleaned = (candidate or "").strip()
            if not cleaned:
                continue
            if cleaned in agenda_ids:
                return cleaned
        return planner_topic_id

    def execute(self, payload: InterviewNextTurnRequest) -> InterviewNextTurnResponse:
        session = self.session_repo.get_by_id(payload.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Khong tim thay phien phong van")

        if session.status != SessionStatus.IN_PROGRESS:
            raise HTTPException(status_code=400, detail="Phien phong van phai o trang thai IN_PROGRESS")

        transcript_text = payload.transcript_text.strip()
        prior_turns = self.turn_repo.list_by_session(session.id)
        role_family = detect_role_family(session.role or "")
        role_entry = self.build_plan_use_case.role_kb.get("roles", {}).get(role_family, {})
        evidence_unit = role_entry.get("evidence_unit") if isinstance(role_entry, dict) else None

        user_intent = classify_utterance_intent(transcript_text)
        detected_issues: list[str] = []
        if user_intent != "answer":
            detected_issues.append(user_intent)

        plan = self.build_plan_use_case.execute(
            session=session,
            turns=prior_turns,
            user_intent=user_intent,
        )

        planner_stage = str(plan.get("stage", "cv_probe"))
        planner_question_type = str(plan.get("question_type", "follow_up"))
        planner_focus = str(plan.get("focus_area", "role_fit"))
        planner_topic_id = str(plan.get("topic_id", "project_depth"))
        planner_should_end = bool(plan.get("should_end_recommended", False))
        current_topic_covered = bool(plan.get("current_topic_covered", False))

        stt_quality = (payload.stt_input_quality or "high").strip().lower() or "high"
        stt_confidence = payload.stt_confidence

        if user_intent in {"ask_repeat", "too_short", "skip", "silence"}:
            rule_profile = {"evidence_tags": [], "depth_tags": [], "depth_score": 0.0}
        else:
            rule_profile = extract_evidence_profile(
                transcript_text=transcript_text,
                role_kb=self.build_plan_use_case.role_kb,
                cv_profile=session.cv_profile_json or {},
                role=session.role,
                role_family=role_family,
            )
        rule_evidence_tags = [str(tag) for tag in rule_profile.get("evidence_tags", [])]
        rule_depth_tags = [str(tag) for tag in rule_profile.get("depth_tags", [])]
        rule_depth_score = self._safe_float(rule_profile.get("depth_score", 0.0))
        topic_id_rule = suggest_topic_from_agenda(
            agenda=plan.get("agenda", []),
            evidence_tags=rule_evidence_tags,
            default_topic_id=planner_topic_id,
        )

        llm_decision: Dict[str, Any] = {
            "source": "none",
            "stage": planner_stage,
            "question_type": planner_question_type,
            "focus_area": planner_focus,
            "topic_id_suggested": None,
            "should_end": False,
            "reason": "clarification_branch" if user_intent in {"ask_repeat", "too_short", "skip", "silence"} else "",
        }

        stage = planner_stage
        question_type = planner_question_type
        focus_area = planner_focus
        topic_id = planner_topic_id
        should_end_final = planner_should_end
        assistant_text = ""

        if user_intent in {"ask_repeat", "too_short", "skip", "silence"}:
            question_type = "clarify"
            assistant_text = fallback_question(stage, user_intent, role=session.role, evidence_unit=evidence_unit)
            evidence_tags = []
            depth_tags = []
            depth_score = 0.0
            topic_id = planner_topic_id
        else:
            context = self.build_context_use_case.build(
                session=session,
                turns=prior_turns,
                payload=payload,
                plan=plan,
                user_intent=user_intent,
                detected_issues=detected_issues,
            )
            context["turn_index"] = payload.turn_index

            try:
                llm_result = self.llm_service.generate_next_turn(context)
            except Exception:
                llm_result = InterviewerTurnResult(
                    next_question_text=fallback_question(stage, "llm_error", role=session.role, evidence_unit=evidence_unit),
                    stage=stage,
                    question_type=question_type,
                    focus_area=focus_area,
                    topic_id_suggested=planner_topic_id,
                    reasoning_tags=["llm_fallback"],
                    detected_issues=["llm_error"],
                    should_end=False,
                )

            llm_stage = llm_result.stage or stage
            llm_question_type = llm_result.question_type or question_type
            llm_focus = llm_result.focus_area or focus_area
            llm_topic_id = llm_result.topic_id_suggested or None
            llm_should_end = bool(llm_result.should_end)
            llm_should_end_reason = llm_result.should_end_reason

            stage = self._clamp_stage(planner_stage=planner_stage, llm_stage=llm_stage)
            if llm_question_type == "topic_transition" and not current_topic_covered:
                question_type = "follow_up"
            else:
                question_type = llm_question_type
            focus_area = llm_focus
            allow_topic_override = question_type == "topic_transition"
            topic_id = self._resolve_topic_id(
                planner_topic_id=planner_topic_id,
                topic_id_rule=topic_id_rule,
                llm_topic_id=llm_topic_id,
                stage=stage,
                allow_override=allow_topic_override,
                agenda=plan.get("agenda", []),
            )

            assistant_text = llm_result.next_question_text
            detected_issues.extend(llm_result.detected_issues)
            should_end_final = planner_should_end or llm_should_end

            llm_evidence_tags = [str(tag).upper() for tag in llm_result.evidence_tags_suggested]
            llm_depth_tags = [str(tag).upper() for tag in llm_result.depth_tags_suggested]
            evidence_tags = self._dedup_preserve_order(rule_evidence_tags + llm_evidence_tags)
            depth_tags = self._dedup_preserve_order(rule_depth_tags + llm_depth_tags)
            depth_score = min(1.0, max(0.0, rule_depth_score + self._llm_depth_bonus(rule_depth_tags, llm_depth_tags)))

            llm_decision = {
                "source": "llm",
                "stage": llm_stage,
                "question_type": llm_question_type,
                "focus_area": llm_focus,
                "topic_id_suggested": llm_topic_id,
                "should_end": llm_should_end,
                "should_end_reason": llm_should_end_reason,
                "evidence_tags_suggested": llm_evidence_tags,
                "depth_tags_suggested": llm_depth_tags,
            }

        safe_question, guardrail_issues = sanitize_question_text(assistant_text)
        if not safe_question:
            safe_question = fallback_question(stage, "guardrail", role=session.role, evidence_unit=evidence_unit)
        detected_issues.extend(guardrail_issues)

        if should_end_final:
            safe_question = "Cam on ban da tham gia buoi phong van. Minh se ket thuc phien tai day."

        planner_decision = {
            "stage": planner_stage,
            "question_type": planner_question_type,
            "focus_area": planner_focus,
            "topic_id": planner_topic_id,
            "coverage_ratio": plan.get("coverage_ratio"),
            "should_end_recommended": planner_should_end,
            "current_topic_covered": current_topic_covered,
        }

        turn = Turn(
            id=str(uuid.uuid4()),
            session_id=session.id,
            turn_index=payload.turn_index,
            question_text=payload.current_question,
            answer_transcript=transcript_text,
            assistant_text=safe_question,
            intent=user_intent,
            focus=focus_area,
            topic_id=topic_id,
            stage=stage,
            question_type=question_type,
            evidence_tags=evidence_tags,
            depth_score=depth_score,
            depth_tags=depth_tags,
            stt_quality=stt_quality,
            stt_confidence=stt_confidence,
            planner_decision=planner_decision,
            llm_decision=llm_decision,
        )
        self.turn_repo.save(turn)

        session.current_turn += 1
        is_completed = should_end_final or InterviewRules.is_session_complete(
            current_turn=session.current_turn,
            max_turns=session.max_turns,
        )
        self.session_repo.save(session)

        return InterviewNextTurnResponse(
            assistant_text=safe_question,
            intent="follow_up" if user_intent == "answer" else (turn.intent or "follow_up"),
            focus=focus_area,
            is_completed=is_completed,
            stage=stage,
            question_type=question_type,
            topic_id=topic_id,
            depth_score=depth_score,
            evidence_tags=evidence_tags,
            depth_tags=depth_tags,
            planner_decision=planner_decision,
            llm_decision=llm_decision,
            detected_issues=self._dedup_preserve_order(detected_issues),
        )
