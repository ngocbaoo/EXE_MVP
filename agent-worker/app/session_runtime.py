from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

from app.backend_client import BackendApiClient
from app.config import WorkerConfig
from app.models import InternalSessionStartRequest
from app.state_machine import TurnTakingStateMachine


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class CandidateUtterance:
    transcript_text: str
    stt_confidence: Optional[float] = None


class InterviewRuntimeSession:
    def __init__(self, request: InternalSessionStartRequest, config: WorkerConfig):
        self.request = request
        self.config = config
        self.state_machine = TurnTakingStateMachine()
        self.backend = BackendApiClient(base_api_url=request.backend_api_url)
        self.turn_index = int(request.turn_index_seed or 0)
        self.current_question = (request.first_question or "").strip()
        self.heartbeat_at = _utc_now()
        self.last_error: Optional[str] = None
        self._task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()
        self._utterance_queue: asyncio.Queue[CandidateUtterance] = asyncio.Queue()
        self._avatar_ws = None
        self._interrupt_lock = asyncio.Lock()
        self._last_interrupt_ts = 0.0

    async def start(self):
        if self._task and not self._task.done():
            return
        self._task = asyncio.create_task(self._run(), name=f"runtime:{self.request.session_id}")

    async def stop(self, reason: str = ""):
        self._stop_event.set()
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            except Exception:
                pass
        await self._close_avatar_ws()
        self.state_machine.on_stop()
        self.heartbeat_at = _utc_now()
        if reason:
            self.last_error = reason[:300]

    async def ingest_candidate_utterance(self, transcript_text: str, stt_confidence: Optional[float] = None):
        cleaned = (transcript_text or "").strip()
        if not cleaned:
            return

        if self.state_machine.state == "ai_speaking":
            await self._maybe_interrupt()

        await self._utterance_queue.put(CandidateUtterance(transcript_text=cleaned, stt_confidence=stt_confidence))
        self.heartbeat_at = _utc_now()

    def health(self) -> dict[str, Any]:
        return {
            "status": self.state_machine.state if self.state_machine.state != "stopped" else "stopped",
            "session_id": self.request.session_id,
            "state": self.state_machine.state,
            "heartbeat_at": self.heartbeat_at,
            "error": self.last_error or self.state_machine.last_error,
        }

    async def _run(self):
        try:
            self.state_machine.transition("connecting")
            await self._connect_avatar_ws()
            await self._speak_text(self.current_question, is_opening=True)
            self.state_machine.on_start_listening()
            await self._send_avatar_control("agent.start_listening")

            while not self._stop_event.is_set():
                try:
                    utterance = await asyncio.wait_for(self._utterance_queue.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    self.heartbeat_at = _utc_now()
                    continue

                await self._handle_utterance(utterance)
                self.heartbeat_at = _utc_now()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.last_error = f"{exc.__class__.__name__}: {exc}"[:500]
            self.state_machine.on_error(self.last_error)
        finally:
            await self._close_avatar_ws()
            if self.state_machine.state != "stopped":
                self.state_machine.on_stop()
            self.heartbeat_at = _utc_now()

    async def _connect_avatar_ws(self):
        try:
            import websockets  # type: ignore
        except Exception:
            self._avatar_ws = None
            return

        try:
            self._avatar_ws = await websockets.connect(
                self.request.avatar_ws_url,
                ping_interval=20,
                ping_timeout=20,
                max_size=8 * 1024 * 1024,
            )
        except Exception:
            self._avatar_ws = None

    async def _close_avatar_ws(self):
        if self._avatar_ws is None:
            return
        try:
            await self._avatar_ws.close()
        except Exception:
            pass
        finally:
            self._avatar_ws = None

    async def _send_avatar_event(self, payload: dict[str, Any]):
        if self._avatar_ws is None:
            return
        try:
            await self._avatar_ws.send(json.dumps(payload, ensure_ascii=False))
        except Exception:
            self._avatar_ws = None

    async def _send_avatar_control(self, event_type: str):
        await self._send_avatar_event({"type": event_type})

    async def _maybe_interrupt(self):
        now = asyncio.get_event_loop().time() * 1000
        async with self._interrupt_lock:
            if now - self._last_interrupt_ts < self.config.interrupt_cooldown_ms:
                return
            self._last_interrupt_ts = now
            self.state_machine.on_interrupt()
            await self._send_avatar_control("agent.interrupt")
            await self._send_avatar_control("agent.start_listening")
            self.state_machine.on_start_listening()

    async def _speak_text(self, text: str, *, is_opening: bool = False):
        cleaned = (text or "").strip()
        if not cleaned:
            return

        self.state_machine.on_ai_speaking()
        await self._send_avatar_control("agent.stop_listening")
        tts = self.backend.synthesize_tts(cleaned)
        audio_base64 = str(tts.get("audio_base64") or "").strip()
        sample_rate = int(tts.get("sample_rate") or 24000)

        await self._send_avatar_event(
            {
                "type": "agent.speak",
                "text": cleaned,
                "audio": {
                    "encoding": "pcm_s16le",
                    "sample_rate": sample_rate,
                    "channels": 1,
                    "data": audio_base64,
                },
                "meta": {
                    "is_opening": bool(is_opening),
                },
            }
        )
        await self._send_avatar_control("agent.start_listening")
        self.state_machine.on_start_listening()

    async def _handle_utterance(self, utterance: CandidateUtterance):
        text = (utterance.transcript_text or "").strip()
        if not text:
            return
        self.state_machine.on_candidate_speaking()
        self.state_machine.on_thinking()

        next_turn = self.backend.next_turn(
            session_id=self.request.session_id,
            turn_index=self.turn_index,
            current_question=self.current_question,
            transcript_text=text,
            stt_confidence=utterance.stt_confidence,
        )
        assistant_text = str(next_turn.get("assistant_text", "")).strip()
        is_completed = bool(next_turn.get("is_completed"))
        if assistant_text:
            self.current_question = assistant_text
            await self._speak_text(assistant_text)

        self.turn_index += 1
        if is_completed:
            self.backend.end_session(self.request.session_id)
            await self.stop(reason="session_completed")


class SessionRuntimeManager:
    def __init__(self, config: WorkerConfig):
        self.config = config
        self._sessions: dict[str, InterviewRuntimeSession] = {}
        self._lock = asyncio.Lock()

    async def start_session(self, request: InternalSessionStartRequest) -> dict[str, Any]:
        async with self._lock:
            existing = self._sessions.get(request.session_id)
            if existing:
                return {
                    "status": existing.state_machine.state,
                    "session_id": request.session_id,
                    "heartbeat_at": existing.heartbeat_at,
                }
            runtime = InterviewRuntimeSession(request=request, config=self.config)
            self._sessions[request.session_id] = runtime
            await runtime.start()
            return {
                "status": "ready",
                "session_id": request.session_id,
                "heartbeat_at": runtime.heartbeat_at,
            }

    async def stop_session(self, session_id: str, reason: str = "") -> dict[str, Any]:
        async with self._lock:
            runtime = self._sessions.pop(session_id, None)
        if runtime:
            await runtime.stop(reason=reason)
        return {
            "status": "stopped",
            "session_id": session_id,
            "reason": reason or "",
        }

    def get_health(self, session_id: str) -> dict[str, Any]:
        runtime = self._sessions.get(session_id)
        if not runtime:
            return {
                "status": "not_found",
                "session_id": session_id,
            }
        return runtime.health()

    async def ingest_candidate_utterance(
        self,
        *,
        session_id: str,
        transcript_text: str,
        stt_confidence: Optional[float] = None,
    ) -> dict[str, Any]:
        runtime = self._sessions.get(session_id)
        if not runtime:
            return {
                "status": "not_found",
                "session_id": session_id,
            }
        await runtime.ingest_candidate_utterance(transcript_text=transcript_text, stt_confidence=stt_confidence)
        return {
            "status": "queued",
            "session_id": session_id,
            "state": runtime.state_machine.state,
        }
