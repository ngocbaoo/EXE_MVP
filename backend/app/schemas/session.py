from typing import Literal
from enum import Enum
from pydantic import BaseModel, field_validator

ALLOWED_ROLES = ("AI", "Data", "Frontend", "Backend", "SWE", "BA", "Marketing", "HR")
ALLOWED_LEVELS = ("intern", "fresher", "junior")

ROLE_ALIASES = {
    "ai": "AI",
    "artificial intelligence": "AI",
    "ml": "AI",
    "machine learning": "AI",
    "data": "Data",
    "data analyst": "Data",
    "data science": "Data",
    "data scientist": "Data",
    "frontend": "Frontend",
    "front end": "Frontend",
    "backend": "Backend",
    "back end": "Backend",
    "swe": "SWE",
    "software engineer": "SWE",
    "developer": "SWE",
    "ba": "BA",
    "business analyst": "BA",
    "marketing": "Marketing",
    "hr": "HR",
    "human resources": "HR",
    "recruiter": "HR",
    "tuyen dung": "HR",
}

LEVEL_ALIASES = {
    "intern": "intern",
    "internship": "intern",
    "fresher": "fresher",
    "entry": "fresher",
    "entry-level": "fresher",
    "junior": "junior",
    "jr": "junior",
}

class SessionStatus(str, Enum):
    CREATED = "CREATED"
    CV_UPLOADED = "CV_UPLOADED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

class SessionCreateRequest(BaseModel):
    user_name: str
    role: Literal["AI", "Data", "Frontend", "Backend", "SWE", "BA", "Marketing", "HR"]
    level: Literal["intern", "fresher", "junior"]
    language: str = "vi"

    @field_validator("user_name")
    @classmethod
    def validate_user_name(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("Ten ung vien khong duoc de trong")
        return cleaned

    @field_validator("role", mode="before")
    @classmethod
    def normalize_role(cls, value: str) -> str:
        text = str(value or "").strip()
        key = text.lower()
        mapped = ROLE_ALIASES.get(key)
        if mapped:
            return mapped

        # Accept exact canonical labels in any casing.
        for role in ALLOWED_ROLES:
            if role.lower() == key:
                return role

        raise ValueError("Role khong hop le. Ho tro: AI, Data, Frontend, Backend, SWE, BA, Marketing, HR")

    @field_validator("level", mode="before")
    @classmethod
    def normalize_level(cls, value: str) -> str:
        text = str(value or "").strip().lower()
        mapped = LEVEL_ALIASES.get(text)
        if mapped:
            return mapped
        raise ValueError("Level khong hop le. Ho tro: intern, fresher, junior")

class SessionCreateResponse(BaseModel):
    session_id: str
    status: SessionStatus
    max_turns: int

class SessionEndRequest(BaseModel):
    session_id: str

class SessionEndResponse(BaseModel):
    status: SessionStatus
