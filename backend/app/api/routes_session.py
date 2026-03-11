from fastapi import APIRouter, Depends
from app.schemas.session import (
    SessionCreateRequest,
    SessionCreateResponse,
    SessionEndRequest,
    SessionEndResponse,
)
from app.schemas.report import FinalReport
from app.core.dependencies import (
    get_create_session_use_case,
    get_end_session_use_case,
    get_get_report_use_case
)
from app.application.usecases.create_session import CreateSessionUseCase
from app.application.usecases.end_session import EndSessionUseCase
from app.application.usecases.get_report import GetReportUseCase

router = APIRouter()

@router.post("/create", response_model=SessionCreateResponse)
def create_session(
    request: SessionCreateRequest,
    use_case: CreateSessionUseCase = Depends(get_create_session_use_case)
):
    return use_case.execute(request)

@router.post("/end", response_model=SessionEndResponse)
def end_session(
    request: SessionEndRequest,
    use_case: EndSessionUseCase = Depends(get_end_session_use_case)
):
    return use_case.execute(request)

@router.get("/{session_id}/report", response_model=FinalReport)
def get_report(
    session_id: str,
    use_case: GetReportUseCase = Depends(get_get_report_use_case)
):
    return use_case.execute(session_id)
