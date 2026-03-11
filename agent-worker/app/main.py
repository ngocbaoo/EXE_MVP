from __future__ import annotations

from fastapi import Depends, FastAPI, Header, HTTPException

from app.config import WorkerConfig
from app.models import (
    InternalCandidateUtteranceRequest,
    InternalSessionHealthResponse,
    InternalSessionStartRequest,
    InternalSessionStartResponse,
    InternalSessionStopRequest,
    InternalSessionStopResponse,
)
from app.session_runtime import SessionRuntimeManager

app = FastAPI(title="AI Interview Agent Worker", version="0.1.0")
config = WorkerConfig.from_env()
manager = SessionRuntimeManager(config=config)


def require_internal_auth(x_internal_token: str = Header(default="")):
    expected = config.internal_token
    if not expected:
        raise HTTPException(status_code=500, detail="AGENT_INTERNAL_TOKEN is not configured")
    if x_internal_token != expected:
        raise HTTPException(status_code=401, detail="Invalid internal token")


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "agent-worker",
    }


@app.post("/internal/sessions/start", response_model=InternalSessionStartResponse, dependencies=[Depends(require_internal_auth)])
async def internal_start_session(request: InternalSessionStartRequest):
    result = await manager.start_session(request)
    return InternalSessionStartResponse(
        status=str(result.get("status", "ready")),
        session_id=request.session_id,
        heartbeat_at=result.get("heartbeat_at"),
    )


@app.post("/internal/sessions/stop", response_model=InternalSessionStopResponse, dependencies=[Depends(require_internal_auth)])
async def internal_stop_session(request: InternalSessionStopRequest):
    result = await manager.stop_session(
        session_id=request.session_id,
        reason=(request.reason or "").strip(),
    )
    return InternalSessionStopResponse(
        status=str(result.get("status", "stopped")),
        session_id=request.session_id,
        reason=result.get("reason"),
    )


@app.get("/internal/sessions/{session_id}/health", response_model=InternalSessionHealthResponse, dependencies=[Depends(require_internal_auth)])
def internal_session_health(session_id: str):
    result = manager.get_health(session_id)
    return InternalSessionHealthResponse(
        status=str(result.get("status", "unknown")),
        session_id=session_id,
        state=result.get("state"),
        heartbeat_at=result.get("heartbeat_at"),
        error=result.get("error"),
    )


@app.post("/internal/sessions/{session_id}/utterance", dependencies=[Depends(require_internal_auth)])
async def internal_candidate_utterance(session_id: str, request: InternalCandidateUtteranceRequest):
    result = await manager.ingest_candidate_utterance(
        session_id=session_id,
        transcript_text=request.transcript_text,
        stt_confidence=request.stt_confidence,
    )
    return result
