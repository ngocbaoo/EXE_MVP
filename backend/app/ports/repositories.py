from typing import Protocol, Optional, List
from app.domain.entities.session import Session
from app.domain.entities.turn import Turn
from app.domain.entities.report import Report

class SessionRepositoryPort(Protocol):
    def save(self, session: Session) -> Session:
        ...

    def get_by_id(self, session_id: str) -> Optional[Session]:
        ...

class TurnRepositoryPort(Protocol):
    def save(self, turn: Turn) -> Turn:
        ...

    def get_by_id(self, turn_id: str) -> Optional[Turn]:
        ...

    def get_by_session_and_index(self, session_id: str, turn_index: int) -> Optional[Turn]:
        ...

    def list_by_session(self, session_id: str) -> List[Turn]:
        ...

class ReportRepositoryPort(Protocol):
    def save(self, report: Report) -> Report:
        ...

    def get_by_session_id(self, session_id: str) -> Optional[Report]:
        ...
