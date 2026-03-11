import time
from typing import Any, Dict, Optional

from app.ports.stt_service import STTServicePort
from app.schemas.stt import STTTranscribeResponse


class OpenAISTTService(STTServicePort):
    def __init__(self, *, api_key: str, model: str = "gpt-4o-mini-transcribe"):
        self.api_key = api_key
        self.model = model
        self._client = None

    def _get_client(self):
        if self._client is None:
            from openai import OpenAI  # type: ignore

            self._client = OpenAI(api_key=self.api_key)
        return self._client

    def _extract_text(self, response: Any) -> str:
        if hasattr(response, "text") and isinstance(response.text, str):
            return response.text.strip()
        if isinstance(response, dict):
            text = response.get("text")
            if isinstance(text, str):
                return text.strip()
        return ""

    def _extract_language(self, response: Any) -> Optional[str]:
        if hasattr(response, "language") and isinstance(response.language, str):
            return response.language.strip()
        if isinstance(response, dict):
            language = response.get("language")
            if isinstance(language, str):
                return language.strip()
        return None

    def _to_dict(self, response: Any) -> Optional[Dict[str, Any]]:
        if isinstance(response, dict):
            return response
        if hasattr(response, "model_dump"):
            payload = response.model_dump()
            if isinstance(payload, dict):
                return payload
        return None

    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
        prompt: Optional[str] = None,
    ) -> STTTranscribeResponse:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured for STT_PROVIDER=openai")

        started_at = time.perf_counter()
        with open(audio_path, "rb") as audio_file:
            response = self._get_client().audio.transcriptions.create(
                model=self.model,
                file=audio_file,
                language=language or "vi",
                prompt=prompt or None,
            )
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        text = self._extract_text(response)
        detected_language = self._extract_language(response) or (language or "vi")

        return STTTranscribeResponse(
            text=text,
            language=detected_language,
            source="server",
            is_final=True,
            provider="openai",
            latency_ms=latency_ms,
            raw_text=text,
            normalized_text=text,
            raw=self._to_dict(response),
        )
