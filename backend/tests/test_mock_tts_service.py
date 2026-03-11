from app.adapters.ai.mock_tts_service import MockTTSService


def test_mock_tts_url_output():
    service = MockTTSService()
    response = service.synthesize(text="Xin chao", output_type="url")
    assert response.audio_url
    assert response.audio_base64 is None


def test_mock_tts_base64_output():
    service = MockTTSService()
    response = service.synthesize(text="Xin chao", output_type="base64")
    assert response.audio_base64
    assert response.mime_type == "audio/wav"
    assert response.sample_rate == 24000
    assert response.audio_url.startswith("data:audio/wav;base64,")

