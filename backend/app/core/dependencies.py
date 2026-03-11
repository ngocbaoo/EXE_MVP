import os
import re
from functools import lru_cache
from pathlib import Path

from fastapi import Depends
from sqlalchemy.orm import Session
from dotenv import load_dotenv

from app.application.usecases.build_interview_context import BuildInterviewContextUseCase
from app.application.usecases.build_interview_plan import BuildInterviewPlanUseCase
from app.application.usecases.build_stt_prompt import BuildSTTPromptUseCase
from app.application.usecases.end_avatar_session import EndAvatarSessionUseCase
from app.application.usecases.get_realtime_session_state import GetRealtimeSessionStateUseCase
from app.db.database import get_db
from app.core.domain_adaptation import DomainAdaptationService
from app.core.prompt_registry import PromptRegistry
from app.application.usecases.start_realtime_session import StartRealtimeSessionUseCase
from app.application.usecases.start_avatar_session import StartAvatarSessionUseCase
from app.application.usecases.stop_realtime_session import StopRealtimeSessionUseCase

# Repositories
from app.adapters.repositories.sqlite_report_repo import SQLiteReportRepository
from app.adapters.repositories.sqlite_session_repo import SQLiteSessionRepository
from app.adapters.repositories.sqlite_turn_repo import SQLiteTurnRepository

# Adapters
from app.adapters.ai.gemini_cv_service import GeminiCVService
from app.adapters.ai.gemini_evaluator_llm import GeminiEvaluatorLLM
from app.adapters.ai.gemini_interviewer_llm import GeminiInterviewerLLM
from app.adapters.ai.mock_cv_service import MockCVService
from app.adapters.ai.mock_interviewer_llm import MockInterviewLLM
from app.adapters.ai.mock_evaluator_llm import MockEvaluatorLLM
from app.adapters.ai.mock_stt_service import MockSTTService
from app.adapters.ai.mock_avatar_service import MockAvatarService
from app.adapters.ai.mock_tts_service import MockTTSService
from app.adapters.ai.liveavatar_service import LiveAvatarService
from app.adapters.ai.openai_stt_service import OpenAISTTService
from app.adapters.ai.openai_tts_service import OpenAITTSService
from app.adapters.runtime.http_agent_runtime_client import HttpAgentRuntimeClient
from app.adapters.runtime.mock_agent_runtime import MockAgentRuntime

# Use Cases
from app.application.usecases.create_session import CreateSessionUseCase
from app.application.usecases.get_report import GetReportUseCase
from app.application.usecases.end_session import EndSessionUseCase
from app.application.usecases.process_next_turn import ProcessNextTurnUseCase
from app.application.usecases.start_interview import StartInterviewUseCase
from app.application.usecases.upload_cv import UploadCVUseCase

# Always load backend/.env so adapter factories can read keys in local runs.
BACKEND_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(BACKEND_ENV_PATH, override=False)

# Dependency providers
def get_session_repo(db: Session = Depends(get_db)):
    return SQLiteSessionRepository(db)

def get_turn_repo(db: Session = Depends(get_db)):
    return SQLiteTurnRepository(db)

def get_report_repo(db: Session = Depends(get_db)):
    return SQLiteReportRepository(db)


@lru_cache(maxsize=1)
def get_domain_adaptation_service():
    return DomainAdaptationService()


def get_build_stt_prompt_use_case(
    domain_adaptation: DomainAdaptationService = Depends(get_domain_adaptation_service),
):
    return BuildSTTPromptUseCase(domain_adaptation)


@lru_cache(maxsize=1)
def get_prompt_registry():
    return PromptRegistry()


@lru_cache(maxsize=1)
def get_build_interview_plan_use_case():
    return BuildInterviewPlanUseCase()


@lru_cache(maxsize=1)
def get_build_interview_context_use_case():
    return BuildInterviewContextUseCase()


def _parse_csv_env(name: str) -> list[str]:
    raw = os.getenv(name, "")
    return [value.strip() for value in re.split(r"[,;\n]+", raw) if value.strip()]


def _resolve_gemini_api_keys() -> list[str]:
    api_keys = _parse_csv_env("GEMINI_API_KEYS")
    single_api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if single_api_key and single_api_key not in api_keys:
        api_keys.insert(0, single_api_key)
    return api_keys


def _resolve_gemini_models(*env_names: str) -> list[str]:
    models: list[str] = []
    for env_name in env_names:
        models.extend(_parse_csv_env(env_name))
    models = [model for model in models if model]

    single_model = os.getenv("GEMINI_MODEL", "").strip()
    if single_model and single_model not in models:
        models.insert(0, single_model)

    if not models:
        models = ["gemini-2.5-flash", "gemini-2.5-flash-lite"]
    return models


# Adapter Factories (using .env config later)
def get_cv_service():
    provider = os.getenv("CV_PROVIDER", "hybrid").strip().lower()
    if provider == "openai":
        provider = "gemini"
    gemini_api_keys = _resolve_gemini_api_keys()
    gemini_models = _resolve_gemini_models("GEMINI_MODELS")

    if provider == "mock":
        return MockCVService()
    if provider == "gemini":
        return GeminiCVService(api_keys=gemini_api_keys, models=gemini_models, require_llm=True)
    if provider == "hybrid":
        return GeminiCVService(api_keys=gemini_api_keys, models=gemini_models, require_llm=False)

    return MockCVService()


def get_stt_service():
    provider = os.getenv("STT_PROVIDER", "mock").strip().lower()

    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        model = os.getenv("OPENAI_STT_MODEL", "gpt-4o-mini-transcribe").strip() or "gpt-4o-mini-transcribe"
        return OpenAISTTService(api_key=api_key, model=model)

    return MockSTTService()


def get_interview_llm():
    provider = os.getenv("LLM_PROVIDER", "mock").strip().lower()
    if provider in {"gemini", "openai"}:
        api_keys = _resolve_gemini_api_keys()
        models = _resolve_gemini_models("GEMINI_INTERVIEW_MODELS", "GEMINI_MODELS")
        prompt_registry = get_prompt_registry()
        if api_keys:
            return GeminiInterviewerLLM(api_keys=api_keys, models=models, prompt_registry=prompt_registry)
    return MockInterviewLLM()


def get_evaluator_llm():
    provider = os.getenv("LLM_PROVIDER", "mock").strip().lower()
    if provider in {"gemini", "openai"}:
        api_keys = _resolve_gemini_api_keys()
        models = _resolve_gemini_models("GEMINI_EVALUATOR_MODELS", "GEMINI_MODELS")
        prompt_registry = get_prompt_registry()
        if api_keys:
            return GeminiEvaluatorLLM(api_keys=api_keys, models=models, prompt_registry=prompt_registry)
    return MockEvaluatorLLM()


def get_tts_service():
    provider = os.getenv("TTS_PROVIDER", "mock").strip().lower()
    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        model = os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts").strip() or "gpt-4o-mini-tts"
        voice = os.getenv("OPENAI_TTS_VOICE", "alloy").strip() or "alloy"
        sample_rate = int(os.getenv("OPENAI_TTS_SAMPLE_RATE", "24000").strip() or "24000")
        return OpenAITTSService(
            api_key=api_key,
            model=model,
            default_voice=voice,
            sample_rate=sample_rate,
        )
    return MockTTSService()


def get_avatar_service():
    provider = os.getenv("AVATAR_PROVIDER", "mock").strip().lower()
    mode = os.getenv("LIVEAVATAR_MODE", "lite").strip().lower() or "lite"
    avatar_id = os.getenv("LIVEAVATAR_AVATAR_ID", "licensed-pro").strip() or "licensed-pro"
    sandbox_raw = os.getenv("LIVEAVATAR_SANDBOX", "true").strip().lower()
    sandbox = sandbox_raw not in {"0", "false", "no", "off"}

    if provider == "liveavatar":
        api_key = os.getenv("LIVEAVATAR_API_KEY", "").strip()
        base_url = os.getenv("LIVEAVATAR_BASE_URL", "https://api.liveavatar.com").strip()
        token_path = os.getenv("LIVEAVATAR_TOKEN_PATH", "/v1/sessions/token").strip()
        start_path = os.getenv("LIVEAVATAR_START_PATH", "/v1/sessions/start").strip()
        end_path = os.getenv("LIVEAVATAR_END_PATH", "/v1/sessions/stop").strip()
        timeout_sec = int(os.getenv("LIVEAVATAR_TIMEOUT_SEC", "15").strip() or "15")
        if api_key:
            return LiveAvatarService(
                api_key=api_key,
                mode=mode,
                avatar_id=avatar_id,
                sandbox=sandbox,
                base_url=base_url,
                token_path=token_path,
                start_path=start_path,
                end_path=end_path,
                timeout_sec=timeout_sec,
            )
    return MockAvatarService(mode=mode, avatar_id=avatar_id)


@lru_cache(maxsize=1)
def get_agent_runtime():
    provider = os.getenv("AGENT_RUNTIME_PROVIDER", "mock").strip().lower()
    if provider == "http":
        base_url = os.getenv("AGENT_WORKER_URL", "").strip()
        internal_token = os.getenv("AGENT_INTERNAL_TOKEN", "").strip()
        timeout_sec = int(os.getenv("AGENT_WORKER_TIMEOUT_SEC", "15").strip() or "15")
        if base_url and internal_token:
            try:
                return HttpAgentRuntimeClient(
                    base_url=base_url,
                    internal_token=internal_token,
                    timeout_sec=timeout_sec,
                )
            except Exception:
                pass
    return MockAgentRuntime()


# Use Case Factories
def get_create_session_use_case(repo=Depends(get_session_repo)):
    return CreateSessionUseCase(repo)


def get_start_interview_use_case(repo=Depends(get_session_repo)):
    return StartInterviewUseCase(repo)

def get_end_session_use_case(
    s_repo=Depends(get_session_repo),
    t_repo=Depends(get_turn_repo),
    r_repo=Depends(get_report_repo),
    evaluator=Depends(get_evaluator_llm),
    prompt_registry=Depends(get_prompt_registry),
):
    return EndSessionUseCase(s_repo, t_repo, r_repo, evaluator, prompt_registry)

def get_get_report_use_case(repo=Depends(get_report_repo)):
    return GetReportUseCase(repo)


def get_upload_cv_use_case(repo=Depends(get_session_repo), cv=Depends(get_cv_service)):
    return UploadCVUseCase(repo, cv)


def get_process_next_turn_use_case(
    s_repo=Depends(get_session_repo),
    t_repo=Depends(get_turn_repo),
    llm=Depends(get_interview_llm),
    plan_builder=Depends(get_build_interview_plan_use_case),
    context_builder=Depends(get_build_interview_context_use_case),
):
    return ProcessNextTurnUseCase(s_repo, t_repo, llm, plan_builder, context_builder)


def get_start_avatar_session_use_case(
    s_repo=Depends(get_session_repo),
    avatar_service=Depends(get_avatar_service),
):
    return StartAvatarSessionUseCase(s_repo, avatar_service)


def get_end_avatar_session_use_case(
    s_repo=Depends(get_session_repo),
    avatar_service=Depends(get_avatar_service),
):
    return EndAvatarSessionUseCase(s_repo, avatar_service)


def get_start_realtime_session_use_case(
    s_repo=Depends(get_session_repo),
    avatar_service=Depends(get_avatar_service),
    agent_runtime=Depends(get_agent_runtime),
    start_interview=Depends(get_start_interview_use_case),
):
    return StartRealtimeSessionUseCase(s_repo, avatar_service, agent_runtime, start_interview)


def get_stop_realtime_session_use_case(
    s_repo=Depends(get_session_repo),
    avatar_service=Depends(get_avatar_service),
    agent_runtime=Depends(get_agent_runtime),
):
    return StopRealtimeSessionUseCase(s_repo, avatar_service, agent_runtime)


def get_realtime_session_state_use_case(
    s_repo=Depends(get_session_repo),
    agent_runtime=Depends(get_agent_runtime),
):
    return GetRealtimeSessionStateUseCase(s_repo, agent_runtime)
