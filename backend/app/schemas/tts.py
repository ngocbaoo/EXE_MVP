from typing import Literal, Optional

from pydantic import BaseModel

class TTSRequest(BaseModel):
    text: str
    voice: str = "default"
    output_type: Literal["url", "base64"] = "url"

class TTSResponse(BaseModel):
    audio_url: str
    audio_base64: Optional[str] = None
    mime_type: Optional[str] = None
    sample_rate: Optional[int] = None
