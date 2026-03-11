from fastapi import APIRouter, Depends
from app.schemas.tts import TTSRequest, TTSResponse
from app.core.dependencies import get_tts_service
from app.ports.tts_service import TTSServicePort

router = APIRouter()

@router.post("", response_model=TTSResponse)
def synthesize_tts(
    request: TTSRequest,
    tts_service: TTSServicePort = Depends(get_tts_service)
):
    return tts_service.synthesize(
        text=request.text,
        voice=request.voice,
        output_type=request.output_type,
    )
