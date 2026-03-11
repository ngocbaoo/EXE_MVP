from __future__ import annotations

from app.ports.agent_runtime import AgentRuntimePort
from app.ports.repositories import SessionRepositoryPort
from app.schemas.realtime import RealtimeSessionStateResponse


class GetRealtimeSessionStateUseCase:
    def __init__(
        self,
        session_repo: SessionRepositoryPort,
        agent_runtime: AgentRuntimePort,
    ):
        self.session_repo = session_repo
        self.agent_runtime = agent_runtime

    def execute(self, session_id: str) -> RealtimeSessionStateResponse:
        session = self.session_repo.get_by_id(session_id)
        if not session:
            return RealtimeSessionStateResponse(
                session_id=session_id,
                transport=None,
                agent_status="not_found",
            )

        agent_status = session.agent_runtime_status
        agent_error = session.agent_runtime_error
        heartbeat_at = session.agent_last_heartbeat_at
        if session.realtime_transport == "livekit_full" and session.agent_runtime_status not in {None, "idle"}:
            try:
                health = self.agent_runtime.get_session_health(session_id=session.id)
                status = str(health.get("status", "")).strip()
                if status:
                    agent_status = status
                hb = health.get("heartbeat_at")
                if isinstance(hb, str) and hb.strip():
                    heartbeat_at = hb.strip()
                err = health.get("error")
                if isinstance(err, str) and err.strip():
                    agent_error = err.strip()
            except Exception as exc:
                agent_error = str(exc)[:300]
                if agent_status not in {"error", "stopped"}:
                    agent_status = "degraded"

        return RealtimeSessionStateResponse(
            session_id=session.id,
            transport=session.realtime_transport,
            room_url=session.livekit_room_url,
            room_name=session.livekit_room_name,
            token_source=session.livekit_token_source,
            candidate_identity=session.candidate_identity,
            interviewer_identity=session.interviewer_identity,
            avatar_status=session.avatar_status,
            agent_status=agent_status,
            agent_error=agent_error,
            agent_last_heartbeat_at=heartbeat_at,
        )
