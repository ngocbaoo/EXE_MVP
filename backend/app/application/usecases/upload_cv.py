from app.ports.cv_service import CVServicePort
from app.ports.repositories import SessionRepositoryPort
from app.schemas.cv import CVProfile
from app.domain.enums import SessionStatus
from fastapi import HTTPException
from typing import Optional

class UploadCVUseCase:
    def __init__(self, session_repo: SessionRepositoryPort, cv_service: CVServicePort):
        self.session_repo = session_repo
        self.cv_service = cv_service

    def execute(
        self,
        *,
        session_id: str,
        file_bytes: bytes,
        file_name: str,
        manual_text: Optional[str] = None,
    ) -> CVProfile:
        session = self.session_repo.get_by_id(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Khong tim thay phien phong van")

        cv_profile = self.cv_service.extract_cv_profile(
            file_bytes=file_bytes,
            file_name=file_name,
            role=session.role,
            level=session.level,
            manual_text=manual_text,
        )
        
        # Save to DB
        session.cv_profile_json = cv_profile.model_dump()
        if session.status == SessionStatus.CREATED:
            session.transition_to(SessionStatus.CV_UPLOADED)
        self.session_repo.save(session)

        return cv_profile
