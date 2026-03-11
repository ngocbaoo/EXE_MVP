from __future__ import annotations

import json
from typing import Any, Dict
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.ports.agent_runtime import AgentRuntimePort


class HttpAgentRuntimeClient(AgentRuntimePort):
    def __init__(
        self,
        *,
        base_url: str,
        internal_token: str,
        timeout_sec: int = 15,
    ):
        self.base_url = base_url.rstrip("/")
        self.internal_token = (internal_token or "").strip()
        self.timeout_sec = int(timeout_sec or 15)
        if not self.base_url:
            raise ValueError("AGENT_WORKER_URL is required")
        if not self.internal_token:
            raise ValueError("AGENT_INTERNAL_TOKEN is required")

    def _request(
        self,
        *,
        path: str,
        method: str = "GET",
        payload: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(
            url=f"{self.base_url}{path}",
            method=method.upper(),
            data=body,
            headers={
                "Content-Type": "application/json",
                "x-internal-token": self.internal_token,
            },
        )
        try:
            with urlopen(request, timeout=self.timeout_sec) as response:
                raw = response.read().decode("utf-8")
                parsed = json.loads(raw) if raw else {}
                if isinstance(parsed, dict):
                    return parsed
                return {"status": "ok"}
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Agent worker HTTP {exc.code}: {detail[:400]}") from exc
        except URLError as exc:
            raise RuntimeError(f"Agent worker connection failed: {exc.reason}") from exc
        except Exception as exc:
            raise RuntimeError(f"Agent worker request failed: {exc.__class__.__name__}") from exc

    def start_session(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request(
            path="/internal/sessions/start",
            method="POST",
            payload=payload,
        )

    def stop_session(self, *, session_id: str, reason: str = "") -> Dict[str, Any]:
        return self._request(
            path="/internal/sessions/stop",
            method="POST",
            payload={"session_id": session_id, "reason": reason},
        )

    def get_session_health(self, *, session_id: str) -> Dict[str, Any]:
        return self._request(path=f"/internal/sessions/{session_id}/health")

    def healthcheck(self) -> Dict[str, Any]:
        return self._request(path="/health")
