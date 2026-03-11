import uuid

from app.domain.entities.session import Session
from app.domain.enums import SessionStatus
from app.domain.rules import InterviewRules
from app.ports.repositories import SessionRepositoryPort
from app.schemas.session import SessionCreateRequest, SessionCreateResponse

class CreateSessionUseCase:
    def __init__(self, session_repo: SessionRepositoryPort):
        self.session_repo = session_repo

    def execute(self, payload: SessionCreateRequest) -> SessionCreateResponse:
        max_turns = InterviewRules.resolve_hard_cap(payload.level)
        session = Session(
            id=str(uuid.uuid4()),
            user_name=payload.user_name,
            role=payload.role,
            level=payload.level,
            language=payload.language,
            status=SessionStatus.CREATED,
            max_turns=max_turns,
            current_turn=0,
        )
        self.session_repo.save(session)
        return SessionCreateResponse(
            session_id=session.id,
            status=session.status,
            max_turns=session.max_turns,
        )
