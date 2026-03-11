import base64
import io
import wave

from app.ports.tts_service import TTSServicePort
from app.schemas.tts import TTSResponse


def _silence_wav_base64(*, sample_rate: int = 24000, duration_ms: int = 500) -> str:
    frame_count = int(sample_rate * (duration_ms / 1000.0))
    silence_pcm = b"\x00\x00" * frame_count
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(silence_pcm)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


class MockTTSService(TTSServicePort):
    def synthesize(
        self,
        text: str,
        voice: str = "default",
        output_type: str = "url",
    ) -> TTSResponse:
        if output_type == "base64":
            audio_base64 = _silence_wav_base64()
            return TTSResponse(
                audio_url=f"data:audio/wav;base64,{audio_base64}",
                audio_base64=audio_base64,
                mime_type="audio/wav",
                sample_rate=24000,
            )
        return TTSResponse(audio_url="http://mock-audio-storage/mock-synthesis.mp3")
