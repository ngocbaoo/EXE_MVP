from typing import Optional

from app.ports.stt_service import STTServicePort
from app.schemas.stt import STTTranscribeResponse

class TranscribeAudioUseCase:
    def __init__(self, stt_service: STTServicePort):
        self.stt_service = stt_service

    def execute(
        self,
        *,
        audio_path: str,
        language: Optional[str] = None,
        prompt: Optional[str] = None,
    ) -> STTTranscribeResponse:
        return self.stt_service.transcribe(audio_path=audio_path, language=language, prompt=prompt)
