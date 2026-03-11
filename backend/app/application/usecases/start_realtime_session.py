from __future__ import annotations

import os
from datetime import datetime, timezone

from fastapi import HTTPException

from app.core.livekit_tokens import mint_livekit_tokens
from app.domain.entities.session import Session
from app.domain.enums import SessionStatus
from app.ports.agent_runtime import AgentRuntimePort
from app.ports.avatar_service import AvatarServicePort
from app.ports.repositories import SessionRepositoryPort
from app.schemas.interview import InterviewStartRequest
from app.schemas.realtime import RealtimeSessionStartRequest, RealtimeSessionStartResponse


class StartRealtimeSessionUseCase:
    def __init__(
        self,
        session_repo: SessionRepositoryPort,
        avatar_service: AvatarServicePort,
        agent_runtime: AgentRuntimePort,
        start_interview_use_case,
    ):
        self.session_repo = session_repo
        self.avatar_service = avatar_service
        self.agent_runtime = agent_runtime
        self.start_interview_use_case = start_interview_use_case

    def _ensure_startable(self, session: Session):
        if session.status in {SessionStatus.COMPLETED, SessionStatus.FAILED}:
            raise HTTPException(status_code=400, detail="Phien phong van da ket thuc")

    def _as_str(self, value: object) -> str:
        return str(value or "").strip()

    def _map_avatar_error(self, error: Exception) -> str:
        raw = self._as_str(error)
        lower = raw.lower()
        if "not supported in sandbox mode" in lower:
            return (
                "Avatar hien tai khong ho tro sandbox mode. "
                "Dat LIVEAVATAR_SANDBOX=false hoac doi LIVEAVATAR_AVATAR_ID hop le cho sandbox."
            )
        if "avatar_id" in lower and ("invalid" in lower or "uuid" in lower):
            return "LIVEAVATAR_AVATAR_ID khong hop le (can UUID avatar duoc cap phep tren provider)."
        if "404" in lower and ("not found" in lower or "detail" in lower):
            return (
                "LiveAvatar endpoint khong ton tai. "
                "Kiem tra LIVEAVATAR_TOKEN_PATH/START_PATH/END_PATH (khuyen nghi /v1/sessions/token, /v1/sessions/start, /v1/sessions/stop)."
            )
        if "403" in lower:
            return "LiveAvatar tu choi truy cap (kiem tra LIVEAVATAR_API_KEY, quota va permission cua account)."
        return f"Khong the tao avatar session: {raw[:250]}"

    def execute(self, payload: RealtimeSessionStartRequest) -> RealtimeSessionStartResponse:
        session = self.session_repo.get_by_id(payload.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Khong tim thay phien phong van")
        self._ensure_startable(session)

        interview_started = self.start_interview_use_case.execute(InterviewStartRequest(session_id=session.id))
        first_question = interview_started.first_question

        if payload.transport == "legacy":
            session.realtime_transport = "legacy"
            session.agent_runtime_status = "idle"
            session.agent_runtime_error = None
            session.livekit_room_url = None
            session.livekit_room_name = None
            session.livekit_token_source = None
            session.candidate_identity = None
            session.interviewer_identity = None
            self.session_repo.save(session)
            return RealtimeSessionStartResponse(
                transport="legacy",
                session_id=session.id,
                agent_status="idle",
                first_question=first_question,
                fallback_mode="legacy",
            )

        candidate_identity = f"candidate:{session.id}"
        interviewer_identity = f"ai_interviewer:{session.id}"
        try:
            avatar_result = self.avatar_service.start_session(
                session_id=session.id,
                quality="standard",
                encoding="pcm16",
                sandbox=None,
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=self._map_avatar_error(exc))
        external_session_id = self._as_str(avatar_result.get("external_session_id"))
        avatar_ws_url = self._as_str(avatar_result.get("ws_url"))
        if not external_session_id or not avatar_ws_url:
            raise HTTPException(
                status_code=502,
                detail="Avatar provider response missing external_session_id or ws_url",
            )

        room_name = self._as_str(avatar_result.get("livekit_room_name")) or f"interview-{session.id[:8]}"
        room_url = self._as_str(avatar_result.get("livekit_room_url"))
        client_token = self._as_str(avatar_result.get("livekit_client_token"))
        agent_token = self._as_str(avatar_result.get("livekit_agent_token"))
        token_source = self._as_str(avatar_result.get("token_source")) or "provider"

        if not (room_url and client_token and agent_token):
            fallback = mint_livekit_tokens(
                livekit_url=os.getenv("LIVEKIT_URL", "").strip(),
                api_key=os.getenv("LIVEKIT_API_KEY", "").strip(),
                api_secret=os.getenv("LIVEKIT_API_SECRET", "").strip(),
                room_name=room_name,
                candidate_identity=candidate_identity,
                interviewer_identity=interviewer_identity,
            )
            if fallback:
                room_url = fallback.room_url
                room_name = fallback.room_name
                client_token = fallback.client_token
                agent_token = fallback.agent_token
                token_source = fallback.token_source

        session.realtime_transport = "livekit_full"
        session.avatar_provider = self._as_str(avatar_result.get("provider")) or session.avatar_provider
        session.avatar_mode = self._as_str(avatar_result.get("mode")) or session.avatar_mode
        session.avatar_external_session_id = external_session_id
        session.avatar_status = "ready"
        session.avatar_expires_at = self._as_str(avatar_result.get("expires_at")) or None
        session.livekit_room_url = room_url or None
        session.livekit_room_name = room_name or None
        session.livekit_token_source = token_source or None
        session.candidate_identity = candidate_identity
        session.interviewer_identity = interviewer_identity
        session.agent_runtime_status = "pending"
        session.agent_runtime_error = None
        session.agent_last_heartbeat_at = None
        self.session_repo.save(session)

        if not (room_url and client_token and agent_token):
            session.agent_runtime_status = "error"
            session.agent_runtime_error = "missing_livekit_tokens"
            self.session_repo.save(session)
            raise HTTPException(
                status_code=502,
                detail="Khong lay duoc LiveKit room/token tu provider va fallback self-managed",
            )

        backend_api_url = (os.getenv("BACKEND_PUBLIC_API_URL", "http://127.0.0.1:8787/api").strip() or "http://127.0.0.1:8787/api").rstrip("/")
        worker_payload = {
            "session_id": session.id,
            "room_url": room_url,
            "room_name": room_name,
            "livekit_agent_token": agent_token,
            "avatar_ws_url": avatar_ws_url,
            "candidate_identity": candidate_identity,
            "interviewer_identity": interviewer_identity,
            "first_question": first_question,
            "turn_index_seed": int(session.current_turn or 0),
            "backend_api_url": backend_api_url,
        }

        try:
            worker_result = self.agent_runtime.start_session(worker_payload)
            status = self._as_str(worker_result.get("status")) or "ready"
            session.agent_runtime_status = status
            session.agent_runtime_error = None
            session.agent_last_heartbeat_at = self._as_str(worker_result.get("heartbeat_at")) or datetime.now(timezone.utc).isoformat()
            self.session_repo.save(session)
            return RealtimeSessionStartResponse(
                transport="livekit_full",
                session_id=session.id,
                room_url=room_url,
                room_name=room_name,
                livekit_client_token=client_token,
                candidate_identity=candidate_identity,
                interviewer_identity=interviewer_identity,
                avatar_external_session_id=external_session_id,
                agent_status=status,
                token_source=token_source,
                first_question=first_question,
                fallback_mode=None,
            )
        except Exception as exc:
            session.agent_runtime_status = "error"
            session.agent_runtime_error = str(exc)[:400]
            self.session_repo.save(session)
            raise HTTPException(
                status_code=502,
                detail=f"Khong the khoi dong agent runtime: {str(exc)[:250]}",
            )
