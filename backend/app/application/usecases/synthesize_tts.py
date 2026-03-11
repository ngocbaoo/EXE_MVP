from app.ports.tts_service import TTSServicePort

class SynthesizeTTSUseCase:
    def __init__(self, tts_service: TTSServicePort):
        self.tts_service = tts_service

    def execute(self, text: str) -> str:
        # Business logic for text preprocessing etc.
        result = self.tts_service.synthesize(text=text)
        return result.audio_url
