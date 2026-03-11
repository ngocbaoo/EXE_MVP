from fastapi import HTTPException

from app.adapters.ai.mock_avatar_service import MockAvatarService
from app.application.usecases.end_avatar_session import EndAvatarSessionUseCase
from app.application.usecases.start_avatar_session import StartAvatarSessionUseCase
from app.domain.entities.session import Session
from app.domain.enums import SessionStatus
from app.schemas.avatar import AvatarSessionEndRequest, AvatarSessionStartRequest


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
        raise RuntimeError("LiveAvatar HTTP 404: {\"detail\":\"Not Found\"}")

    def end_session(self, **kwargs):
        return {"status": "ended"}

    def healthcheck(self):
        return {"status": "ok"}


def _active_session() -> Session:
    return Session(
        id="s-avatar",
        user_name="QA",
        role="Marketing",
        level="junior",
        language="vi",
        status=SessionStatus.IN_PROGRESS,
        max_turns=7,
        current_turn=1,
    )


def test_start_avatar_session_updates_session_metadata():
    repo = InMemorySessionRepo(_active_session())
    service = MockAvatarService(mode="lite", avatar_id="licensed-pro")
    use_case = StartAvatarSessionUseCase(repo, service)

    response = use_case.execute(
        AvatarSessionStartRequest(
            session_id="s-avatar",
            quality="high",
            encoding="pcm16",
            sandbox=True,
        )
    )

    assert response.provider == "mock"
    assert response.external_session_id.startswith("mock-")
    assert response.ws_url.startswith("wss://")
    assert repo.session is not None
    assert repo.session.avatar_status == "ready"
    assert repo.session.avatar_external_session_id == response.external_session_id


def test_start_avatar_session_missing_session_raises_404():
    repo = InMemorySessionRepo(None)
    service = MockAvatarService()
    use_case = StartAvatarSessionUseCase(repo, service)

    try:
        use_case.execute(AvatarSessionStartRequest(session_id="missing"))
        assert False, "Expected HTTPException"
    except HTTPException as exc:
        assert exc.status_code == 404


def test_start_avatar_session_provider_error_raises_502():
    repo = InMemorySessionRepo(_active_session())
    service = FailingAvatarService()
    use_case = StartAvatarSessionUseCase(repo, service)

    try:
        use_case.execute(AvatarSessionStartRequest(session_id="s-avatar"))
        assert False, "Expected HTTPException"
    except HTTPException as exc:
        assert exc.status_code == 502
        assert "Khong the tao avatar session" in str(exc.detail)


def test_end_avatar_session_clears_local_state():
    session = _active_session()
    session.avatar_external_session_id = "mock-s-avatar"
    session.avatar_status = "ready"

    repo = InMemorySessionRepo(session)
    service = MockAvatarService()
    use_case = EndAvatarSessionUseCase(repo, service)

    response = use_case.execute(
        AvatarSessionEndRequest(
            session_id="s-avatar",
            external_session_id="mock-s-avatar",
        )
    )

    assert response.status in {"ended", "ended_with_remote_error"}
    assert repo.session is not None
    assert repo.session.avatar_status == "idle"
    assert repo.session.avatar_external_session_id is None
