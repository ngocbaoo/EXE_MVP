from fastapi import APIRouter, Depends

from app.application.usecases.end_avatar_session import EndAvatarSessionUseCase
from app.application.usecases.start_avatar_session import StartAvatarSessionUseCase
from app.core.dependencies import (
    get_end_avatar_session_use_case,
    get_start_avatar_session_use_case,
)
from app.schemas.avatar import (
    AvatarSessionEndRequest,
    AvatarSessionEndResponse,
    AvatarSessionStartRequest,
    AvatarSessionStartResponse,
)

router = APIRouter()


@router.post("/session/start", response_model=AvatarSessionStartResponse)
def start_avatar_session(
    request: AvatarSessionStartRequest,
    use_case: StartAvatarSessionUseCase = Depends(get_start_avatar_session_use_case),
):
    return use_case.execute(request)


@router.post("/session/end", response_model=AvatarSessionEndResponse)
def end_avatar_session(
    request: AvatarSessionEndRequest,
    use_case: EndAvatarSessionUseCase = Depends(get_end_avatar_session_use_case),
):
    return use_case.execute(request)

