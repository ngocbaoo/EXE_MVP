from typing import Optional

from app.ports.stt_service import STTServicePort
from app.schemas.stt import STTTranscribeResponse


class MockSTTService(STTServicePort):
    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
        prompt: Optional[str] = None,
    ) -> STTTranscribeResponse:
        text = "This is a mock transcription of user's speech."
        return STTTranscribeResponse(
            text=text,
            language=language or "vi",
            source="server",
            is_final=True,
            provider="mock",
            raw_text=text,
            normalized_text=text,
            prompt_version="stt_prompt_v1",
        )
