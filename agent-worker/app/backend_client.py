from __future__ import annotations

import json
from typing import Any, Dict
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class BackendApiClient:
    def __init__(self, *, base_api_url: str, timeout_sec: int = 20):
        self.base_api_url = (base_api_url or "").rstrip("/")
        self.timeout_sec = int(timeout_sec or 20)
        if not self.base_api_url:
            raise ValueError("backend_api_url is required")

    def _post_json(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        request = Request(
            url=f"{self.base_api_url}{path}",
            method="POST",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=self.timeout_sec) as response:
                raw = response.read().decode("utf-8")
                parsed = json.loads(raw) if raw else {}
                if isinstance(parsed, dict):
                    return parsed
                return {}
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Backend HTTP {exc.code}: {detail[:300]}") from exc
        except URLError as exc:
            raise RuntimeError(f"Backend connection failed: {exc.reason}") from exc
        except Exception as exc:
            raise RuntimeError(f"Backend request failed: {exc.__class__.__name__}") from exc

    def synthesize_tts(self, text: str) -> Dict[str, Any]:
        return self._post_json(
            "/tts",
            {
                "text": text,
                "output_type": "base64",
            },
        )

    def next_turn(
        self,
        *,
        session_id: str,
        turn_index: int,
        current_question: str,
        transcript_text: str,
        stt_confidence: float | None = None,
    ) -> Dict[str, Any]:
        payload = {
            "session_id": session_id,
            "turn_index": turn_index,
            "current_question": current_question,
            "transcript_text": transcript_text,
            "stt_input_quality": "high",
        }
        if stt_confidence is not None:
            payload["stt_confidence"] = stt_confidence
        return self._post_json("/interview/next-turn", payload)

    def end_session(self, session_id: str) -> Dict[str, Any]:
        return self._post_json("/session/end", {"session_id": session_id})
