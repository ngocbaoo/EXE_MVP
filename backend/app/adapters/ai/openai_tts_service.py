import base64

from app.ports.tts_service import TTSServicePort
from app.schemas.tts import TTSResponse


class OpenAITTSService(TTSServicePort):
    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gpt-4o-mini-tts",
        default_voice: str = "alloy",
        sample_rate: int = 24000,
    ):
        self.api_key = (api_key or "").strip()
        self.model = (model or "gpt-4o-mini-tts").strip()
        self.default_voice = (default_voice or "alloy").strip()
        self.sample_rate = int(sample_rate or 24000)
        self._client = None

    def _get_client(self):
        if self._client is None:
            from openai import OpenAI  # type: ignore

            self._client = OpenAI(api_key=self.api_key)
        return self._client

    def _synthesize_wav_bytes(self, *, text: str, voice: str) -> bytes:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured for TTS_PROVIDER=openai")
        if not text.strip():
            raise RuntimeError("TTS text is empty")

        client = self._get_client()
        try:
            response = client.audio.speech.create(
                model=self.model,
                voice=voice,
                input=text,
                format="wav",
            )
        except TypeError:
            # Backward compatibility with older SDK parameter names.
            response = client.audio.speech.create(
                model=self.model,
                voice=voice,
                input=text,
                response_format="wav",
            )

        if hasattr(response, "read"):
            data = response.read()
            if isinstance(data, bytes):
                return data
        if hasattr(response, "content") and isinstance(response.content, bytes):
            return response.content
        if isinstance(response, bytes):
            return response
        raise RuntimeError("OpenAI TTS returned empty audio payload")

    def synthesize(
        self,
        text: str,
        voice: str = "default",
        output_type: str = "url",
    ) -> TTSResponse:
        resolved_voice = voice if voice and voice != "default" else self.default_voice
        audio_bytes = self._synthesize_wav_bytes(text=text, voice=resolved_voice)
        encoded = base64.b64encode(audio_bytes).decode("ascii")
        data_uri = f"data:audio/wav;base64,{encoded}"

        if output_type == "base64":
            return TTSResponse(
                audio_url=data_uri,
                audio_base64=encoded,
                mime_type="audio/wav",
                sample_rate=self.sample_rate,
            )

        return TTSResponse(
            audio_url=data_uri,
            audio_base64=None,
            mime_type="audio/wav",
            sample_rate=self.sample_rate,
        )
