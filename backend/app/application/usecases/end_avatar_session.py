from __future__ import annotations

from fastapi import HTTPException

from app.ports.avatar_service import AvatarServicePort
from app.ports.repositories import SessionRepositoryPort
from app.schemas.avatar import AvatarSessionEndRequest, AvatarSessionEndResponse


class EndAvatarSessionUseCase:
    def __init__(
        self,
        session_repo: SessionRepositoryPort,
        avatar_service: AvatarServicePort,
    ):
        self.session_repo = session_repo
        self.avatar_service = avatar_service

    def execute(self, payload: AvatarSessionEndRequest) -> AvatarSessionEndResponse:
        session = self.session_repo.get_by_id(payload.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Khong tim thay phien phong van")

        external_session_id = (
            payload.external_session_id
            or session.avatar_external_session_id
            or ""
        ).strip()

        if not external_session_id:
            session.avatar_status = "idle"
            session.avatar_external_session_id = None
            session.avatar_expires_at = None
            self.session_repo.save(session)
            return AvatarSessionEndResponse(status="idle")

        try:
            result = self.avatar_service.end_session(
                session_id=session.id,
                external_session_id=external_session_id,
            )
            status = str(result.get("status", "ended"))
        except Exception:
            # We still clear local state to avoid leaked sessions in app state.
            status = "ended_with_remote_error"

        session.avatar_status = "idle"
        session.avatar_external_session_id = None
        session.avatar_expires_at = None
        self.session_repo.save(session)
        return AvatarSessionEndResponse(status=status)

