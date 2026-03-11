from app.application.usecases.build_interview_context import BuildInterviewContextUseCase
from app.application.usecases.build_interview_plan import BuildInterviewPlanUseCase
from app.application.usecases.process_next_turn import ProcessNextTurnUseCase
from app.domain.entities.session import Session
from app.domain.entities.turn import Turn
from app.domain.enums import SessionStatus
from app.schemas.interview import InterviewNextTurnRequest
from app.schemas.llm import InterviewerTurnResult


class InMemorySessionRepo:
    def __init__(self, session: Session):
        self.session = session

    def save(self, session: Session) -> Session:
        self.session = session
        return session

    def get_by_id(self, session_id: str):
        return self.session if self.session.id == session_id else None


class InMemoryTurnRepo:
    def __init__(self):
        self.turns: list[Turn] = []

    def save(self, turn: Turn) -> Turn:
        existing = next((item for item in self.turns if item.id == turn.id), None)
        if existing:
            self.turns = [item if item.id != turn.id else turn for item in self.turns]
        else:
            self.turns.append(turn)
        return turn

    def get_by_id(self, turn_id: str):
        return next((item for item in self.turns if item.id == turn_id), None)

    def get_by_session_and_index(self, session_id: str, turn_index: int):
        return next(
            (
                item
                for item in self.turns
                if item.session_id == session_id and item.turn_index == turn_index
            ),
            None,
        )

    def list_by_session(self, session_id: str):
        return sorted(
            [item for item in self.turns if item.session_id == session_id],
            key=lambda item: item.turn_index,
        )


class StubInterviewLLM:
    def __init__(self):
        self.calls = 0

    def generate_next_turn(self, context):
        self.calls += 1
        stage = context["plan"]["stage"]
        return InterviewerTurnResult(
            next_question_text="Ban co the chia se them mot vi du cu the? Ban da do ket qua nhu the nao?",
            stage=stage,
            question_type=context["plan"]["question_type"],
            focus_area=context["plan"]["focus_area"],
            reasoning_tags=["stub"],
            detected_issues=[],
            should_end=False,
        )


def _build_session(current_turn: int = 0, max_turns: int = 3) -> Session:
    return Session(
        id="s1",
        user_name="QA",
        role="software engineer",
        level="junior",
        language="vi",
        status=SessionStatus.IN_PROGRESS,
        max_turns=max_turns,
        current_turn=current_turn,
    )


def _build_use_case(session: Session):
    session_repo = InMemorySessionRepo(session)
    turn_repo = InMemoryTurnRepo()
    llm = StubInterviewLLM()
    use_case = ProcessNextTurnUseCase(
        session_repo=session_repo,
        turn_repo=turn_repo,
        llm_service=llm,
        build_plan_use_case=BuildInterviewPlanUseCase(),
        build_context_use_case=BuildInterviewContextUseCase(),
    )
    return use_case, session_repo, turn_repo, llm


def test_process_turn_normal_answer_uses_llm_and_updates_state():
    use_case, session_repo, turn_repo, llm = _build_use_case(_build_session())
    response = use_case.execute(
        InterviewNextTurnRequest(
            session_id="s1",
            turn_index=0,
            current_question="Hay gioi thieu ve ban than",
            transcript_text="Em da lam backend internship voi FastAPI va Docker trong 8 thang",
        )
    )

    assert llm.calls == 1
    assert response.intent == "follow_up"
    assert response.is_completed is False
    assert response.assistant_text.endswith("?")
    assert response.assistant_text.count("?") == 1
    assert isinstance(response.topic_id, str) and response.topic_id
    assert isinstance(response.depth_score, float)
    assert isinstance(response.evidence_tags, list)
    assert isinstance(response.planner_decision, dict)
    assert isinstance(response.llm_decision, dict)
    assert session_repo.session.current_turn == 1
    assert len(turn_repo.turns) == 1


def test_process_turn_ask_repeat_skips_llm():
    use_case, _, turn_repo, llm = _build_use_case(_build_session())
    response = use_case.execute(
        InterviewNextTurnRequest(
            session_id="s1",
            turn_index=0,
            current_question="Hay mo ta du an gan nhat",
            transcript_text="ban co the nhac lai cau hoi khong",
        )
    )

    assert llm.calls == 0
    assert response.intent == "ask_repeat"
    assert response.question_type == "clarify"
    assert response.depth_score == 0.0
    assert "ask_repeat" in response.detected_issues
    assert len(turn_repo.turns) == 1


def test_process_turn_marks_completed_on_max_turn():
    use_case, session_repo, _, llm = _build_use_case(_build_session(current_turn=2, max_turns=3))
    response = use_case.execute(
        InterviewNextTurnRequest(
            session_id="s1",
            turn_index=2,
            current_question="Ban tiep can debugging the nao?",
            transcript_text="Em thu tai lap loi, doc log va viet test regression de tranh tai phat",
        )
    )

    assert llm.calls == 1
    assert response.is_completed is True
    assert session_repo.session.current_turn == 3
