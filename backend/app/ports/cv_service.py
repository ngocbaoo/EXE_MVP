from typing import Optional, Protocol
from app.schemas.cv import CVProfile

class CVServicePort(Protocol):
    def extract_cv_profile(
        self,
        *,
        file_bytes: bytes,
        file_name: str,
        role: str,
        level: str,
        manual_text: Optional[str] = None,
    ) -> CVProfile:
        ...
