from typing import Protocol
from app.schemas.tts import TTSResponse

class TTSServicePort(Protocol):
    def synthesize(
        self,
        text: str,
        voice: str = "default",
        output_type: str = "url",
    ) -> TTSResponse:
        ...
