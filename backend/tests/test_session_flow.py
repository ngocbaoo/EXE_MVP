import uuid

from app.application.usecases.create_session import CreateSessionUseCase
from app.application.usecases.end_session import EndSessionUseCase
from app.core.prompt_registry import PromptRegistry
from app.domain.entities.report import Report
from app.domain.entities.session import Session
from app.domain.entities.turn import Turn
from app.domain.enums import SessionStatus as DomainSessionStatus
from app.schemas.session import SessionCreateRequest, SessionEndRequest, SessionStatus as SchemaSessionStatus
from app.schemas.llm import EvaluatorReportResult


class InMemorySessionRepo:
    def __init__(self):
        self.sessions: dict[str, Session] = {}

    def save(self, session: Session) -> Session:
        self.sessions[session.id] = session
        return session

    def get_by_id(self, session_id: str):
        return self.sessions.get(session_id)


class InMemoryTurnRepo:
    def __init__(self):
        self.turns: list[Turn] = []

    def save(self, turn: Turn) -> Turn:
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
        return [item for item in self.turns if item.session_id == session_id]


class InMemoryReportRepo:
    def __init__(self):
        self.reports: dict[str, Report] = {}

    def save(self, report: Report) -> Report:
        self.reports[report.session_id] = report
        return report

    def get_by_session_id(self, session_id: str):
        return self.reports.get(session_id)


class StubEvaluatorLLM:
    def generate_final_report(self, context):
        return EvaluatorReportResult(
            overall_score=81,
            dimension_scores={"communication": 80, "clarity": 82, "role_fit": 81},
            strengths=["Tra loi co cau truc"],
            weaknesses=["Can them metric cu the"],
            red_flags=[],
            improvement_plan=["Dung STAR cho moi cau behavioral"],
            sample_better_answers=["Toi da toi uu quy trinh va giam thoi gian xu ly 25%."],
            final_summary="Ung vien co nen tang on, can tang do sau bang chung.",
        )


def test_create_session():
    session_repo = InMemorySessionRepo()
    use_case = CreateSessionUseCase(session_repo)

    response = use_case.execute(
        SessionCreateRequest(
            user_name="QA",
            role="software engineer",
            level="junior",
            language="vi",
        )
    )

    assert response.status == SchemaSessionStatus.CREATED
    assert response.max_turns == 7
    saved = session_repo.get_by_id(response.session_id)
    assert saved is not None
    assert saved.current_turn == 0


def test_create_session_resolves_turn_cap_by_level():
    session_repo = InMemorySessionRepo()
    use_case = CreateSessionUseCase(session_repo)

    intern = use_case.execute(
        SessionCreateRequest(
            user_name="Intern",
            role="backend",
            level="intern",
            language="vi",
        )
    )
    fresher = use_case.execute(
        SessionCreateRequest(
            user_name="Fresher",
            role="backend",
            level="fresher",
            language="vi",
        )
    )

    assert intern.max_turns == 5
    assert fresher.max_turns == 6


def test_end_session():
    session_repo = InMemorySessionRepo()
    turn_repo = InMemoryTurnRepo()
    report_repo = InMemoryReportRepo()

    session = Session(
        id=str(uuid.uuid4()),
        user_name="QA",
        role="software engineer",
        level="junior",
        language="vi",
        status=DomainSessionStatus.IN_PROGRESS,
        max_turns=5,
        current_turn=2,
    )
    session_repo.save(session)

    turn_repo.save(
        Turn(
            id=str(uuid.uuid4()),
            session_id=session.id,
            turn_index=0,
            question_text="Hay gioi thieu ban than",
            answer_transcript="Em co 1 nam lam backend internship.",
            assistant_text="Ban co the mo ta du an da lam?",
        )
    )

    use_case = EndSessionUseCase(
        session_repo=session_repo,
        turn_repo=turn_repo,
        report_repo=report_repo,
        evaluator_llm=StubEvaluatorLLM(),
        prompt_registry=PromptRegistry(),
    )

    response = use_case.execute(SessionEndRequest(session_id=session.id))
    report = report_repo.get_by_session_id(session.id)

    assert response.status == SchemaSessionStatus.COMPLETED
    assert report is not None
    assert report.overall_score == 81
    assert report.full_report_json["feedback"] == "Ung vien co nen tang on, can tang do sau bang chung."
