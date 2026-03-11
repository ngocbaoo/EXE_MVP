from fastapi import APIRouter, Depends

from app.application.usecases.get_realtime_session_state import GetRealtimeSessionStateUseCase
from app.application.usecases.start_realtime_session import StartRealtimeSessionUseCase
from app.application.usecases.stop_realtime_session import StopRealtimeSessionUseCase
from app.core.dependencies import (
    get_realtime_session_state_use_case,
    get_start_realtime_session_use_case,
    get_stop_realtime_session_use_case,
)
from app.schemas.realtime import (
    RealtimeSessionStartRequest,
    RealtimeSessionStartResponse,
    RealtimeSessionStateResponse,
    RealtimeSessionStopRequest,
    RealtimeSessionStopResponse,
)

router = APIRouter()


@router.post("/session/start", response_model=RealtimeSessionStartResponse)
def start_realtime_session(
    request: RealtimeSessionStartRequest,
    use_case: StartRealtimeSessionUseCase = Depends(get_start_realtime_session_use_case),
):
    return use_case.execute(request)


@router.post("/session/stop", response_model=RealtimeSessionStopResponse)
def stop_realtime_session(
    request: RealtimeSessionStopRequest,
    use_case: StopRealtimeSessionUseCase = Depends(get_stop_realtime_session_use_case),
):
    return use_case.execute(request)


@router.get("/session/{session_id}/state", response_model=RealtimeSessionStateResponse)
def get_realtime_session_state(
    session_id: str,
    use_case: GetRealtimeSessionStateUseCase = Depends(get_realtime_session_state_use_case),
):
    return use_case.execute(session_id)
