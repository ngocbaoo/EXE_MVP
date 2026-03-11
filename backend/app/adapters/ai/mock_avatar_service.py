from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from app.ports.avatar_service import AvatarServicePort


class MockAvatarService(AvatarServicePort):
    def __init__(self, *, mode: str = "lite", avatar_id: str = "licensed-pro"):
        self.mode = mode
        self.avatar_id = avatar_id

    def start_session(
        self,
        *,
        session_id: str,
        quality: Optional[str] = None,
        encoding: Optional[str] = None,
        sandbox: Optional[bool] = None,
    ) -> Dict[str, Any]:
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
        return {
            "provider": "mock",
            "mode": self.mode,
            "avatar_id": self.avatar_id,
            "external_session_id": f"mock-{session_id}",
            "ws_url": "wss://mock.local/avatar",
            "expires_at": expires_at.isoformat(),
            "livekit_room_url": "wss://mock.local/livekit",
            "livekit_room_name": f"mock-room-{session_id[:8]}",
            "livekit_client_token": f"mock-client-token-{session_id}",
            "livekit_agent_token": f"mock-agent-token-{session_id}",
            "token_source": "mock_provider",
            "connection_meta": {
                "quality": quality or "standard",
                "encoding": encoding or "pcm16",
                "sandbox": bool(sandbox) if sandbox is not None else True,
            },
        }

    def end_session(
        self,
        *,
        session_id: str,
        external_session_id: str,
    ) -> Dict[str, Any]:
        return {
            "status": "ended",
            "provider": "mock",
            "session_id": session_id,
            "external_session_id": external_session_id,
        }

    def healthcheck(self) -> Dict[str, Any]:
        return {"status": "ok", "provider": "mock", "mode": self.mode}
