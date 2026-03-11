from pathlib import Path
import time
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.application.usecases.build_stt_prompt import BuildSTTPromptUseCase
from app.core.audio_utils import preprocess_audio_file, save_audio_bytes
from app.core.domain_adaptation import DomainAdaptationService
from app.schemas.stt import STTTranscribeResponse
from app.core.dependencies import (
    get_build_stt_prompt_use_case,
    get_domain_adaptation_service,
    get_session_repo,
    get_stt_service,
    get_turn_repo,
)
from app.ports.repositories import SessionRepositoryPort, TurnRepositoryPort
from app.ports.stt_service import STTServicePort

router = APIRouter()
_AUDIO_STORAGE_DIR = Path(__file__).resolve().parents[2] / "storage" / "audio"

@router.post("/transcribe", response_model=STTTranscribeResponse)
async def transcribe_audio(
    audio_file: UploadFile = File(...),
    session_id: Optional[str] = Form(None),
    role_id: Optional[str] = Form(None),
    browser_interim: Optional[str] = Form(None),
    language: str = Form("vi"),
    stt_service: STTServicePort = Depends(get_stt_service),
    session_repo: SessionRepositoryPort = Depends(get_session_repo),
    turn_repo: TurnRepositoryPort = Depends(get_turn_repo),
    prompt_builder: BuildSTTPromptUseCase = Depends(get_build_stt_prompt_use_case),
    domain_adaptation: DomainAdaptationService = Depends(get_domain_adaptation_service),
):
    session = session_repo.get_by_id(session_id) if session_id else None
    recent_turns = turn_repo.list_by_session(session_id)[-5:] if session_id else []

    stt_prompt, prompt_version = prompt_builder.execute(
        session=session,
        recent_turns=recent_turns,
        role_hint=role_id,
        language=language,
        browser_interim=browser_interim,
    )

    session_terms = domain_adaptation.collect_session_terms(
        session=session,
        recent_turns=recent_turns,
        role_hint=role_id,
    )

    if browser_interim and browser_interim.strip():
        browser_raw = browser_interim.strip()
        browser_normalized = domain_adaptation.normalize_transcript(
            browser_raw,
            session_terms=session_terms,
        )
        return STTTranscribeResponse(
            text=browser_normalized.normalized_text or browser_raw,
            language=language,
            source="browser_interim",
            is_final=True,
            provider="browser_interim",
            latency_ms=0,
            raw_text=browser_raw,
            normalized_text=browser_normalized.normalized_text,
            corrections=browser_normalized.corrections,
            prompt_version=prompt_version,
            raw={
                "is_noise": browser_normalized.is_noise,
                "used_audio_provider": False,
            },
        )

    file_bytes = await audio_file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="File am thanh rong")

    saved_path = save_audio_bytes(file_bytes, audio_file.filename or "recording.webm", _AUDIO_STORAGE_DIR)
    processed_path = preprocess_audio_file(saved_path, _AUDIO_STORAGE_DIR)

    started_at = time.perf_counter()
    try:
        stt_response = stt_service.transcribe(
            audio_path=str(processed_path),
            language=language,
            prompt=stt_prompt,
        )
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - started_at) * 1000)
        if browser_interim and browser_interim.strip():
            fallback_raw = browser_interim.strip()
            fallback_normalized = domain_adaptation.normalize_transcript(
                fallback_raw,
                session_terms=session_terms,
            )
            return STTTranscribeResponse(
                text=fallback_normalized.normalized_text or fallback_raw,
                language=language,
                source="browser_fallback",
                is_final=True,
                provider="browser_interim",
                latency_ms=elapsed_ms,
                raw_text=fallback_raw,
                normalized_text=fallback_normalized.normalized_text,
                corrections=fallback_normalized.corrections,
                prompt_version=prompt_version,
                raw={
                    "audio_path": str(processed_path),
                    "is_noise": fallback_normalized.is_noise,
                    "provider_error": exc.__class__.__name__,
                    "provider_error_message": str(exc)[:200],
                },
            )
        raise HTTPException(
            status_code=502,
            detail=f"Dich vu STT gap loi: {exc.__class__.__name__}",
        ) from exc

    elapsed_ms = int((time.perf_counter() - started_at) * 1000)
    raw_text = (stt_response.raw_text or stt_response.text or "").strip()
    normalized = domain_adaptation.normalize_transcript(raw_text, session_terms=session_terms)

    stt_response.raw_text = raw_text
    stt_response.normalized_text = normalized.normalized_text
    stt_response.text = normalized.normalized_text or raw_text
    stt_response.corrections = normalized.corrections
    stt_response.prompt_version = prompt_version
    stt_response.language = stt_response.language or language
    stt_response.latency_ms = stt_response.latency_ms or elapsed_ms
    stt_response.raw = stt_response.raw or {}
    stt_response.raw["audio_path"] = str(processed_path)
    stt_response.raw["is_noise"] = normalized.is_noise
    if browser_interim:
        stt_response.raw["browser_interim"] = browser_interim

    return stt_response
