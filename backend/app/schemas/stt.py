from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class STTTranscribeResponse(BaseModel):
    text: str
    language: str = "vi"
    source: str = "server"
    is_final: bool = True
    provider: str = "mock"
    latency_ms: int = 0
    raw_text: Optional[str] = None
    normalized_text: Optional[str] = None
    corrections: List[str] = Field(default_factory=list)
    prompt_version: Optional[str] = None
    raw: Optional[Dict[str, Any]] = None
