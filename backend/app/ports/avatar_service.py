from typing import Any, Dict, Optional, Protocol


class AvatarServicePort(Protocol):
    def start_session(
        self,
        *,
        session_id: str,
        quality: Optional[str] = None,
        encoding: Optional[str] = None,
        sandbox: Optional[bool] = None,
    ) -> Dict[str, Any]:
        ...

    def end_session(
        self,
        *,
        session_id: str,
        external_session_id: str,
    ) -> Dict[str, Any]:
        ...

    def healthcheck(self) -> Dict[str, Any]:
        ...

