from fastapi import HTTPException

from app.adapters.ai.mock_avatar_service import MockAvatarService
from app.adapters.runtime.mock_agent_runtime import MockAgentRuntime
from app.application.usecases.start_interview import StartInterviewUseCase
from app.application.usecases.start_realtime_session import StartRealtimeSessionUseCase
from app.application.usecases.stop_realtime_session import StopRealtimeSessionUseCase
from app.domain.entities.session import Session
from app.domain.enums import SessionStatus
from app.schemas.realtime import RealtimeSessionStartRequest, RealtimeSessionStopRequest


class InMemorySessionRepo:
    def __init__(self, session: Session | None):
        self.session = session

    def save(self, session: Session) -> Session:
        self.session = session
        return session

    def get_by_id(self, session_id: str):
        if self.session and self.session.id == session_id:
            return self.session
        return None


class FailingAvatarService:
    def start_session(self, **kwargs):
        raise RuntimeError("LiveAvatar HTTP 403: error code: 1010")

    def end_session(self, **kwargs):
        return {"status": "ended"}

    def healthcheck(self):
        return {"status": "ok"}


def _session(status: SessionStatus = SessionStatus.CREATED) -> Session:
    return Session(
        id="s-realtime",
        user_name="QA",
        role="Marketing",
        level="junior",
        language="vi",
        status=status,
        max_turns=7,
        current_turn=0,
    )


def test_start_realtime_session_livekit_success():
    repo = InMemorySessionRepo(_session())
    avatar = MockAvatarService(mode="full", avatar_id="licensed-pro")
    runtime = MockAgentRuntime()
    start_interview = StartInterviewUseCase(repo)
    use_case = StartRealtimeSessionUseCase(repo, avatar, runtime, start_interview)

    response = use_case.execute(
        RealtimeSessionStartRequest(
            session_id="s-realtime",
            transport="livekit_full",
        )
    )

    assert response.agent_status == "ready"
    assert response.room_url
    assert response.livekit_client_token
    assert response.fallback_mode is None
    assert repo.session is not None
    assert repo.session.realtime_transport == "livekit_full"
    assert repo.session.agent_runtime_status == "ready"
    assert repo.session.avatar_status == "ready"


def test_start_realtime_session_legacy_mode():
    repo = InMemorySessionRepo(_session())
    avatar = MockAvatarService(mode="full", avatar_id="licensed-pro")
    runtime = MockAgentRuntime()
    start_interview = StartInterviewUseCase(repo)
    use_case = StartRealtimeSessionUseCase(repo, avatar, runtime, start_interview)

    response = use_case.execute(
        RealtimeSessionStartRequest(
            session_id="s-realtime",
            transport="legacy",
        )
    )

    assert response.transport == "legacy"
    assert response.agent_status == "idle"
    assert response.fallback_mode == "legacy"


def test_start_realtime_session_avatar_provider_error_raises_502():
    repo = InMemorySessionRepo(_session())
    avatar = FailingAvatarService()
    runtime = MockAgentRuntime()
    start_interview = StartInterviewUseCase(repo)
    use_case = StartRealtimeSessionUseCase(repo, avatar, runtime, start_interview)

    try:
        use_case.execute(
            RealtimeSessionStartRequest(
                session_id="s-realtime",
                transport="livekit_full",
            )
        )
        assert False, "Expected HTTPException"
    except HTTPException as exc:
        assert exc.status_code == 502
        detail = str(exc.detail)
        assert "Khong the tao avatar session" in detail or "LiveAvatar tu choi truy cap" in detail

    assert repo.session is not None
    assert repo.session.agent_runtime_status is None


def test_stop_realtime_session_cleans_state():
    session = _session(status=SessionStatus.IN_PROGRESS)
    session.realtime_transport = "livekit_full"
    session.livekit_room_url = "wss://mock.local/livekit"
    session.livekit_room_name = "mock-room"
    session.livekit_token_source = "mock_provider"
    session.candidate_identity = "candidate:s-realtime"
    session.interviewer_identity = "ai_interviewer:s-realtime"
    session.agent_runtime_status = "ready"
    session.avatar_external_session_id = "mock-s-realtime"
    session.avatar_status = "ready"

    repo = InMemorySessionRepo(session)
    avatar = MockAvatarService(mode="full", avatar_id="licensed-pro")
    runtime = MockAgentRuntime()
    use_case = StopRealtimeSessionUseCase(repo, avatar, runtime)

    response = use_case.execute(
        RealtimeSessionStopRequest(
            session_id="s-realtime",
            reason="user_leave",
        )
    )

    assert response.status == "stopped"
    assert repo.session is not None
    assert repo.session.realtime_transport is None
    assert repo.session.agent_runtime_status == "idle"
    assert repo.session.avatar_external_session_id is None
