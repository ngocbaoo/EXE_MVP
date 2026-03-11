from __future__ import annotations

from typing import Any, Dict

from fastapi import HTTPException

from app.domain.entities.session import Session
from app.domain.enums import SessionStatus
from app.ports.avatar_service import AvatarServicePort
from app.ports.repositories import SessionRepositoryPort
from app.schemas.avatar import AvatarSessionStartRequest, AvatarSessionStartResponse


class StartAvatarSessionUseCase:
    def __init__(
        self,
        session_repo: SessionRepositoryPort,
        avatar_service: AvatarServicePort,
    ):
        self.session_repo = session_repo
        self.avatar_service = avatar_service

    def _ensure_active_session(self, session: Session):
        if session.status in {SessionStatus.COMPLETED, SessionStatus.FAILED}:
            raise HTTPException(status_code=400, detail="Phien phong van da ket thuc")

    def execute(self, payload: AvatarSessionStartRequest) -> AvatarSessionStartResponse:
        session = self.session_repo.get_by_id(payload.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Khong tim thay phien phong van")
        self._ensure_active_session(session)

        try:
            result = self.avatar_service.start_session(
                session_id=session.id,
                quality=payload.quality,
                encoding=payload.encoding,
                sandbox=payload.sandbox,
            )
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Khong the tao avatar session: {str(exc)[:250]}",
            )

        external_session_id = str(result.get("external_session_id", "")).strip()
        ws_url = str(result.get("ws_url", "")).strip()
        if not external_session_id or not ws_url:
            raise HTTPException(
                status_code=502,
                detail="Avatar provider response missing external_session_id or ws_url",
            )

        connection_meta = result.get("connection_meta")
        if not isinstance(connection_meta, dict):
            connection_meta = {}
        connection_meta = dict(connection_meta)
        if payload.quality and "quality" not in connection_meta:
            connection_meta["quality"] = payload.quality
        if payload.encoding and "encoding" not in connection_meta:
            connection_meta["encoding"] = payload.encoding

        session.avatar_provider = str(result.get("provider", "unknown"))
        session.avatar_mode = str(result.get("mode", "lite"))
        session.avatar_external_session_id = external_session_id
        session.avatar_status = "ready"
        session.avatar_expires_at = (
            str(result.get("expires_at")) if result.get("expires_at") is not None else None
        )
        self.session_repo.save(session)

        return AvatarSessionStartResponse(
            provider=session.avatar_provider,
            mode=session.avatar_mode,
            avatar_id=str(result.get("avatar_id", "")),
            external_session_id=external_session_id,
            ws_url=ws_url,
            expires_at=session.avatar_expires_at,
            livekit_room_url=str(result.get("livekit_room_url", "") or "") or None,
            livekit_room_name=str(result.get("livekit_room_name", "") or "") or None,
            livekit_client_token=str(result.get("livekit_client_token", "") or "") or None,
            livekit_agent_token=str(result.get("livekit_agent_token", "") or "") or None,
            token_source=str(result.get("token_source", "") or "") or None,
            connection_meta=connection_meta,
        )
