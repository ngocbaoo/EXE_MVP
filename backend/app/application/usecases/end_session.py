import uuid

from fastapi import HTTPException

from app.core.prompt_registry import PromptRegistry
from app.domain.enums import SessionStatus
from app.domain.entities.report import Report
from app.domain.entities.turn import Turn
from app.ports.llm_service import EvaluatorLLMPort
from app.ports.repositories import (
    SessionRepositoryPort,
    TurnRepositoryPort,
    ReportRepositoryPort,
)
from app.schemas.session import SessionEndRequest, SessionEndResponse
from app.schemas.llm import EvaluatorReportResult

class EndSessionUseCase:
    def __init__(
        self,
        session_repo: SessionRepositoryPort,
        turn_repo: TurnRepositoryPort,
        report_repo: ReportRepositoryPort,
        evaluator_llm: EvaluatorLLMPort,
        prompt_registry: PromptRegistry,
    ):
        self.session_repo = session_repo
        self.turn_repo = turn_repo
        self.report_repo = report_repo
        self.evaluator_llm = evaluator_llm
        self.prompt_registry = prompt_registry

    def execute(self, payload: SessionEndRequest) -> SessionEndResponse:
        session = self.session_repo.get_by_id(payload.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Khong tim thay phien phong van")

        if session.status == SessionStatus.COMPLETED:
            self._ensure_report_exists(session.id)
            return SessionEndResponse(status=session.status.value)

        if session.status != SessionStatus.IN_PROGRESS:
            raise HTTPException(status_code=400, detail="Phien phong van phai o trang thai IN_PROGRESS")

        session.transition_to(SessionStatus.COMPLETED)
        self.session_repo.save(session)
        self._ensure_report_exists(session.id)

        return SessionEndResponse(status=session.status.value)

    def _ensure_report_exists(self, session_id: str) -> None:
        existing_report = self.report_repo.get_by_session_id(session_id)
        if existing_report:
            return

        session = self.session_repo.get_by_id(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Khong tim thay phien phong van")

        turns = self.turn_repo.list_by_session(session_id)
        rubric = self.prompt_registry.load_rubric(role=session.role, level=session.level)
        context = {
            "session": {
                "id": session.id,
                "user_name": session.user_name,
                "role": session.role,
                "level": session.level,
                "language": session.language,
                "max_turns": session.max_turns,
                "current_turn": session.current_turn,
                "cv_profile_json": session.cv_profile_json,
            },
            "turns": [
                {
                    "turn_index": turn.turn_index,
                    "question_text": turn.question_text,
                    "answer_transcript": turn.answer_transcript,
                    "assistant_text": turn.assistant_text,
                    "intent": turn.intent,
                    "focus": turn.focus,
                }
                for turn in turns
            ],
            "rubric": rubric,
        }
        try:
            final_report = self.evaluator_llm.generate_final_report(context)
        except Exception:
            final_report = self._build_fallback_report(turns)
        full_report_json = {
            "dimension_scores": final_report.dimension_scores,
            "strengths": final_report.strengths,
            "weaknesses": final_report.weaknesses,
            "red_flags": final_report.red_flags,
            "improvement_plan": final_report.improvement_plan,
            "sample_better_answers": final_report.sample_better_answers,
            "final_summary": final_report.final_summary,
            # Keep backward compatibility with current frontend rendering.
            "feedback": final_report.final_summary,
        }
        report = Report(
            id=str(uuid.uuid4()),
            session_id=session_id,
            overall_score=final_report.overall_score,
            full_report_json=full_report_json,
        )
        self.report_repo.save(report)

    def _build_fallback_report(self, turns: list[Turn]) -> EvaluatorReportResult:
        answered_turns = [
            turn for turn in turns if isinstance(getattr(turn, "answer_transcript", None), str) and turn.answer_transcript
        ]
        answer_lengths = [len(turn.answer_transcript.split()) for turn in answered_turns]
        avg_length = sum(answer_lengths) / len(answer_lengths) if answer_lengths else 0

        if avg_length >= 25:
            base_score = 78
        elif avg_length >= 12:
            base_score = 68
        elif avg_length >= 6:
            base_score = 58
        else:
            base_score = 48

        return EvaluatorReportResult(
            overall_score=base_score,
            dimension_scores={
                "communication": base_score,
                "clarity": max(0, base_score - 2),
                "confidence": max(0, base_score - 4),
                "relevance": max(0, base_score - 1),
                "problem_solving": max(0, base_score - 3),
                "role_fit": max(0, base_score - 2),
            },
            strengths=["Duy trì được tiến trình hỏi đáp xuyên suốt buổi phỏng vấn."],
            weaknesses=["Cần bổ sung thêm ví dụ và số liệu cụ thể để tăng độ thuyết phục."],
            red_flags=[],
            improvement_plan=[
                "Dùng khung STAR để cấu trúc câu trả lời.",
                "Thêm kết quả đo được cho mỗi dự án đã nêu.",
            ],
            sample_better_answers=[
                "Trong dự án gần nhất, em tối ưu API và giảm latency khoảng 30% sau 2 tuần bằng profiling và cache.",
            ],
            final_summary="Báo cáo được tạo bằng chế độ dự phòng vì evaluator LLM tạm thời chưa sẵn sàng.",
        )
