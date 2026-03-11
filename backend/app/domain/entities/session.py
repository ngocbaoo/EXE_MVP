from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, Any
from app.domain.enums import SessionStatus

@dataclass
class Session:
    id: str
    user_name: str
    role: str
    level: str
    language: str
    status: SessionStatus = SessionStatus.CREATED
    max_turns: int = 7
    current_turn: int = 0
    cv_profile_json: Optional[Dict[str, Any]] = None
    avatar_provider: Optional[str] = None
    avatar_mode: Optional[str] = None
    avatar_external_session_id: Optional[str] = None
    avatar_status: Optional[str] = None
    avatar_expires_at: Optional[str] = None
    realtime_transport: Optional[str] = None
    livekit_room_url: Optional[str] = None
    livekit_room_name: Optional[str] = None
    livekit_token_source: Optional[str] = None
    candidate_identity: Optional[str] = None
    interviewer_identity: Optional[str] = None
    agent_runtime_status: Optional[str] = None
    agent_runtime_error: Optional[str] = None
    agent_last_heartbeat_at: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def can_transition_to(self, new_status: SessionStatus) -> bool:
        from app.domain.rules import SessionStateMachine
        return SessionStateMachine.can_transition(self.status, new_status)

    def transition_to(self, new_status: SessionStatus):
        if not self.can_transition_to(new_status):
            raise ValueError(f"Invalid transition from {self.status} to {new_status}")
        self.status = new_status
        self.updated_at = datetime.utcnow()
