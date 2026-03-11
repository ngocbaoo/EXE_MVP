from fastapi import HTTPException

from app.domain.enums import SessionStatus
from app.ports.repositories import SessionRepositoryPort
from app.schemas.interview import InterviewStartRequest, InterviewStartResponse


class StartInterviewUseCase:
    def __init__(self, session_repo: SessionRepositoryPort):
        self.session_repo = session_repo

    def execute(self, payload: InterviewStartRequest) -> InterviewStartResponse:
        session = self.session_repo.get_by_id(payload.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Khong tim thay phien phong van")

        first_question = (
            f"Chao {session.user_name}, chung ta bat dau buoi phong van vi tri {session.role}. "
            "Ban hay gioi thieu ngan gon ve ban than va muc tieu nghe nghiep hien tai."
        )

        if session.status == SessionStatus.IN_PROGRESS:
            return InterviewStartResponse(
                session_status=session.status.value,
                first_question=first_question,
            )

        try:
            session.transition_to(SessionStatus.IN_PROGRESS)
            self.session_repo.save(session)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

        return InterviewStartResponse(
            session_status=session.status.value,
            first_question=first_question,
        )
