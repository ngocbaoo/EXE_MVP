from fastapi import APIRouter, Depends
from app.schemas.interview import (
    InterviewStartRequest,
    InterviewStartResponse,
    InterviewNextTurnRequest,
    InterviewNextTurnResponse,
)
from app.core.dependencies import get_start_interview_use_case, get_process_next_turn_use_case
from app.application.usecases.start_interview import StartInterviewUseCase
from app.application.usecases.process_next_turn import ProcessNextTurnUseCase

router = APIRouter()

@router.post("/start", response_model=InterviewStartResponse)
def start_interview(
    request: InterviewStartRequest,
    use_case: StartInterviewUseCase = Depends(get_start_interview_use_case)
):
    return use_case.execute(request)

@router.post("/next-turn", response_model=InterviewNextTurnResponse)
def next_turn(
    request: InterviewNextTurnRequest,
    use_case: ProcessNextTurnUseCase = Depends(get_process_next_turn_use_case)
):
    return use_case.execute(request)
