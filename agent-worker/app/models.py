from typing import Optional

from pydantic import BaseModel


class InternalSessionStartRequest(BaseModel):
    session_id: str
    room_url: str
    room_name: str
    livekit_agent_token: str
    avatar_ws_url: str
    candidate_identity: str
    interviewer_identity: str
    first_question: str
    turn_index_seed: int = 0
    backend_api_url: str


class InternalSessionStartResponse(BaseModel):
    status: str
    session_id: str
    heartbeat_at: Optional[str] = None


class InternalSessionStopRequest(BaseModel):
    session_id: str
    reason: Optional[str] = None


class InternalSessionStopResponse(BaseModel):
    status: str
    session_id: str
    reason: Optional[str] = None


class InternalSessionHealthResponse(BaseModel):
    status: str
    session_id: str
    state: Optional[str] = None
    heartbeat_at: Optional[str] = None
    error: Optional[str] = None


class InternalCandidateUtteranceRequest(BaseModel):
    session_id: str
    transcript_text: str
    stt_confidence: Optional[float] = None
