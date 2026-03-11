from typing import Literal, Optional

from pydantic import BaseModel


class RealtimeSessionStartRequest(BaseModel):
    session_id: str
    transport: Literal["livekit_full", "legacy"] = "livekit_full"


class RealtimeSessionStartResponse(BaseModel):
    transport: str
    session_id: str
    room_url: Optional[str] = None
    room_name: Optional[str] = None
    livekit_client_token: Optional[str] = None
    candidate_identity: Optional[str] = None
    interviewer_identity: Optional[str] = None
    avatar_external_session_id: Optional[str] = None
    agent_status: str
    token_source: Optional[str] = None
    first_question: str
    fallback_mode: Optional[str] = None


class RealtimeSessionStopRequest(BaseModel):
    session_id: str
    reason: Optional[str] = None


class RealtimeSessionStopResponse(BaseModel):
    status: str
    agent_status: str
    avatar_status: str


class RealtimeSessionStateResponse(BaseModel):
    session_id: str
    transport: Optional[str] = None
    room_url: Optional[str] = None
    room_name: Optional[str] = None
    token_source: Optional[str] = None
    candidate_identity: Optional[str] = None
    interviewer_identity: Optional[str] = None
    avatar_status: Optional[str] = None
    agent_status: Optional[str] = None
    agent_error: Optional[str] = None
    agent_last_heartbeat_at: Optional[str] = None
