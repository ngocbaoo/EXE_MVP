from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from app.ports.agent_runtime import AgentRuntimePort


class MockAgentRuntime(AgentRuntimePort):
    def __init__(self):
        self._sessions: dict[str, dict[str, Any]] = {}

    def start_session(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        session_id = str(payload.get("session_id", "")).strip()
        if not session_id:
            raise RuntimeError("session_id is required")
        now = datetime.now(timezone.utc).isoformat()
        self._sessions[session_id] = {
            "status": "ready",
            "heartbeat_at": now,
            "payload": payload,
        }
        return {
            "status": "ready",
            "session_id": session_id,
            "heartbeat_at": now,
        }

    def stop_session(self, *, session_id: str, reason: str = "") -> Dict[str, Any]:
        self._sessions.pop(session_id, None)
        return {
            "status": "stopped",
            "session_id": session_id,
            "reason": reason or "",
        }

    def get_session_health(self, *, session_id: str) -> Dict[str, Any]:
        session = self._sessions.get(session_id)
        if not session:
            return {"status": "not_found", "session_id": session_id}
        return {
            "status": str(session.get("status", "ready")),
            "session_id": session_id,
            "heartbeat_at": session.get("heartbeat_at"),
        }

    def healthcheck(self) -> Dict[str, Any]:
        return {
            "status": "ok",
            "provider": "mock",
        }
