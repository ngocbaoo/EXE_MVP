from __future__ import annotations

from app.ports.agent_runtime import AgentRuntimePort
from app.ports.avatar_service import AvatarServicePort
from app.ports.repositories import SessionRepositoryPort
from app.schemas.realtime import RealtimeSessionStopRequest, RealtimeSessionStopResponse


class StopRealtimeSessionUseCase:
    def __init__(
        self,
        session_repo: SessionRepositoryPort,
        avatar_service: AvatarServicePort,
        agent_runtime: AgentRuntimePort,
    ):
        self.session_repo = session_repo
        self.avatar_service = avatar_service
        self.agent_runtime = agent_runtime

    def execute(self, payload: RealtimeSessionStopRequest) -> RealtimeSessionStopResponse:
        session = self.session_repo.get_by_id(payload.session_id)
        if not session:
            return RealtimeSessionStopResponse(
                status="not_found",
                agent_status="unknown",
                avatar_status="unknown",
            )

        try:
            worker_result = self.agent_runtime.stop_session(
                session_id=session.id,
                reason=(payload.reason or "").strip(),
            )
            agent_status = str(worker_result.get("status", "stopped"))
        except Exception:
            agent_status = "stopped_with_error"

        avatar_status = "idle"
        external_session_id = (session.avatar_external_session_id or "").strip()
        if external_session_id:
            try:
                avatar_result = self.avatar_service.end_session(
                    session_id=session.id,
                    external_session_id=external_session_id,
                )
                avatar_status = str(avatar_result.get("status", "ended"))
            except Exception:
                avatar_status = "ended_with_error"

        session.realtime_transport = None
        session.livekit_room_url = None
        session.livekit_room_name = None
        session.livekit_token_source = None
        session.candidate_identity = None
        session.interviewer_identity = None
        session.agent_runtime_status = "idle"
        session.agent_runtime_error = None
        session.agent_last_heartbeat_at = None
        session.avatar_external_session_id = None
        session.avatar_status = "idle"
        session.avatar_expires_at = None
        self.session_repo.save(session)

        return RealtimeSessionStopResponse(
            status="stopped",
            agent_status=agent_status,
            avatar_status=avatar_status,
        )
