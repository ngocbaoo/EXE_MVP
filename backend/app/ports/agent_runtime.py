from typing import Any, Dict, Protocol


class AgentRuntimePort(Protocol):
    def start_session(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        ...

    def stop_session(self, *, session_id: str, reason: str = "") -> Dict[str, Any]:
        ...

    def get_session_health(self, *, session_id: str) -> Dict[str, Any]:
        ...

    def healthcheck(self) -> Dict[str, Any]:
        ...
