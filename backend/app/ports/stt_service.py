from typing import Optional, Protocol

from app.schemas.stt import STTTranscribeResponse

class STTServicePort(Protocol):
    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
        prompt: Optional[str] = None,
    ) -> STTTranscribeResponse:
        ...
