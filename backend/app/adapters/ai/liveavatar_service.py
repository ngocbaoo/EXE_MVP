from __future__ import annotations

import json
from typing import Any, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.ports.avatar_service import AvatarServicePort


class LiveAvatarService(AvatarServicePort):
    def __init__(
        self,
        *,
        api_key: str,
        mode: str = "lite",
        avatar_id: str = "licensed-pro",
        sandbox: bool = True,
        base_url: str = "https://api.liveavatar.com",
        token_path: str = "/v1/sessions/token",
        start_path: str = "/v1/sessions/start",
        end_path: str = "/v1/sessions/stop",
        timeout_sec: int = 15,
    ):
        self.api_key = api_key.strip()
        self.mode = mode.strip() or "lite"
        self.avatar_id = avatar_id.strip() or "licensed-pro"
        self.sandbox = bool(sandbox)
        self.base_url = base_url.rstrip("/")
        self.token_path = token_path.strip() or "/v1/sessions/token"
        self.start_path = start_path.strip() or "/v1/sessions/start"
        self.end_path = end_path.strip() or "/v1/sessions/stop"
        self.timeout_sec = timeout_sec

        if not self.api_key:
            raise ValueError("LIVEAVATAR_API_KEY is required for LiveAvatarService")

    def _normalize_path(self, path: str) -> str:
        candidate = (path or "").strip()
        if not candidate:
            return ""
        if not candidate.startswith("/"):
            return f"/{candidate}"
        return candidate

    def _pick_str(self, sources: list[dict[str, Any]], keys: list[str]) -> str:
        for source in sources:
            if not isinstance(source, dict):
                continue
            for key in keys:
                value = source.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
        return ""

    def _post(
        self,
        path: str,
        payload: Dict[str, Any],
        *,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        merged_headers = {"Content-Type": "application/json", "User-Agent": "ai-interview-mvp/1.0"}
        if headers:
            merged_headers.update(headers)
        request = Request(
            url=f"{self.base_url}{path}",
            method="POST",
            data=body,
            headers=merged_headers,
        )
        try:
            with urlopen(request, timeout=self.timeout_sec) as response:
                raw = response.read().decode("utf-8")
                parsed = json.loads(raw) if raw else {}
                return parsed if isinstance(parsed, dict) else {}
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"LiveAvatar HTTP {exc.code}: {detail[:400]}") from exc
        except URLError as exc:
            raise RuntimeError(f"LiveAvatar connection failed: {exc.reason}") from exc
        except Exception as exc:
            raise RuntimeError(f"LiveAvatar request failed: {exc.__class__.__name__}") from exc

    def _build_start_path_candidates(self) -> list[str]:
        candidates: list[str] = []

        def add(path: str):
            normalized = self._normalize_path(path)
            if normalized and normalized not in candidates:
                candidates.append(normalized)

        add(self.start_path)
        add("/v1/sessions/start")
        add("/v1/session/start")
        add("/v1/sessions/begin")
        add("/v1/session/begin")
        return candidates

    def _build_end_path_candidates(self) -> list[str]:
        candidates: list[str] = []

        def add(path: str):
            normalized = self._normalize_path(path)
            if normalized and normalized not in candidates:
                candidates.append(normalized)

        add(self.end_path)
        add("/v1/sessions/stop")
        add("/v1/session/stop")
        add("/v1/sessions/end")
        add("/v1/session/end")
        return candidates

    def _post_try_paths(
        self,
        paths: list[str],
        payload: Dict[str, Any],
        *,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        last_404: RuntimeError | None = None
        for path in paths:
            try:
                return self._post(path, payload, headers=headers)
            except RuntimeError as exc:
                if "LiveAvatar HTTP 404" in str(exc):
                    last_404 = exc
                    continue
                raise
        tried = ", ".join(paths)
        if last_404 is not None:
            raise RuntimeError(f"{last_404}; tried_paths=[{tried}]")
        raise RuntimeError(f"LiveAvatar request failed with all paths; tried_paths=[{tried}]")

    def _extract_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        nested = data.get("data")
        if isinstance(nested, dict):
            return nested
        return data if isinstance(data, dict) else {}

    def _normalize_mode(self) -> str:
        mode = (self.mode or "").strip().lower()
        if mode == "full":
            return "FULL"
        if mode == "lite":
            return "LITE"
        return mode.upper() or "LITE"

    def start_session(
        self,
        *,
        session_id: str,
        quality: Optional[str] = None,
        encoding: Optional[str] = None,
        sandbox: Optional[bool] = None,
    ) -> Dict[str, Any]:
        token_payload = {
            "session_id": session_id,
            "mode": self._normalize_mode(),
            "avatar_id": self.avatar_id,
            "quality": quality or "standard",  # backward-compatible optional hint
            "encoding": encoding or "pcm16",  # backward-compatible optional hint
            "is_sandbox": self.sandbox if sandbox is None else bool(sandbox),
        }
        token_data = self._post(
            self.token_path,
            token_payload,
            headers={"X-API-KEY": self.api_key},
        )
        token_session = self._extract_data(token_data)
        session_token = self._pick_str(
            [token_session],
            ["session_token", "token", "access_token"],
        )
        token_session_id = self._pick_str([token_session], ["session_id", "id"]) or session_id
        if not session_token:
            raise RuntimeError("LiveAvatar token response missing session_token")

        start_payload = {"session_id": token_session_id}
        start_data = self._post_try_paths(
            self._build_start_path_candidates(),
            start_payload,
            headers={"Authorization": f"Bearer {session_token}"},
        )
        session = self._extract_data(start_data)
        connection_meta = session.get("connection_meta", {}) if isinstance(session.get("connection_meta"), dict) else {}
        livekit_info = session.get("livekit", {}) if isinstance(session.get("livekit"), dict) else {}

        if "session_token" not in connection_meta:
            # Keep token in memory for downstream caller if they need strict stop/session ops.
            connection_meta["session_token"] = session_token

        sources: list[dict[str, Any]] = [session, connection_meta, livekit_info, token_session]
        livekit_room_url = self._pick_str(
            sources,
            [
                "livekit_room_url",
                "room_url",
                "livekit_url",
                "url",
            ],
        )
        livekit_room_name = self._pick_str(
            sources,
            [
                "livekit_room_name",
                "room_name",
                "room",
            ],
        )
        livekit_client_token = self._pick_str(
            sources,
            [
                "livekit_client_token",
                "client_token",
                "livekit_token",
                "token",
            ],
        )
        livekit_agent_token = self._pick_str(
            sources,
            [
                "livekit_agent_token",
                "agent_token",
            ],
        )
        token_source = self._pick_str(sources, ["token_source"]) or ("provider" if livekit_client_token else "")

        return {
            "provider": "liveavatar",
            "mode": str(session.get("mode", self.mode)),
            "avatar_id": str(session.get("avatar_id", self.avatar_id)),
            "external_session_id": str(
                session.get("external_session_id")
                or session.get("session_id")
                or session.get("id")
                or token_session_id
                or ""
            ),
            "ws_url": str(session.get("ws_url") or session.get("websocket_url") or ""),
            "expires_at": session.get("expires_at"),
            "livekit_room_url": livekit_room_url,
            "livekit_room_name": livekit_room_name,
            "livekit_client_token": livekit_client_token,
            "livekit_agent_token": livekit_agent_token,
            "token_source": token_source,
            "connection_meta": connection_meta,
        }

    def end_session(
        self,
        *,
        session_id: str,
        external_session_id: str,
    ) -> Dict[str, Any]:
        payload = {
            "session_id": external_session_id or session_id,
        }
        data = self._post_try_paths(
            self._build_end_path_candidates(),
            payload,
            headers={"X-API-KEY": self.api_key},
        )
        parsed = self._extract_data(data) if isinstance(data, dict) else {}
        if not parsed:
            return {"status": "ended"}
        return {
            "status": str(parsed.get("status", "ended")),
            "provider": "liveavatar",
        }

    def healthcheck(self) -> Dict[str, Any]:
        return {"status": "ok", "provider": "liveavatar", "mode": self.mode}
