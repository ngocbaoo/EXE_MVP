from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class AvatarSessionStartRequest(BaseModel):
    session_id: str
    quality: Optional[str] = None
    encoding: Optional[str] = None
    sandbox: Optional[bool] = None


class AvatarSessionStartResponse(BaseModel):
    provider: str
    mode: str
    avatar_id: str
    external_session_id: str
    ws_url: str
    expires_at: Optional[str] = None
    livekit_room_url: Optional[str] = None
    livekit_room_name: Optional[str] = None
    livekit_client_token: Optional[str] = None
    livekit_agent_token: Optional[str] = None
    token_source: Optional[str] = None
    connection_meta: Dict[str, Any] = Field(default_factory=dict)


class AvatarSessionEndRequest(BaseModel):
    session_id: str
    external_session_id: Optional[str] = None


class AvatarSessionEndResponse(BaseModel):
    status: str
