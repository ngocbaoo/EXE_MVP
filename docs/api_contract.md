# API Contract v0.1

## Core Principles
- All responses include a standard error format if failed.
- All endpoints prefixed with `/api`.
- Mock modes can be enabled via `.env` to return hardcoded schemas without real AI inference.

---

## Standard Error Schema
```json
{
  "status": "error",
  "error_code": "string",
  "message": "string",
  "details": {}
}
```

---

## 1. Session Management

### 1.1 Create Session
- **POST** `/api/session/create`
- **Request:**
  ```json
  {
    "user_name": "string",
    "role": "string",
    "level": "string",
    "language": "string" // default "vi"
  }
  ```
- **Response:**
  ```json
  {
    "session_id": "uuid",
    "status": "CREATED",
    "max_turns": 7
  }
  ```
  - `max_turns` is resolved by level:
    - `intern`: 5
    - `fresher`: 6
    - `junior`: 7

### 1.2 Upload CV
- **POST** `/api/cv/upload`
- **Request:** `multipart/form-data` with `file` (pdf/docx) and `session_id`
- **Response:**
  ```json
  {
    "cv_profile": {
      "skills": ["Python", "FastAPI"],
      "experience_years": 3,
      "summary": "Backend developer..."
    }
  }
  ```

### 1.3 Start Interview
- **POST** `/api/interview/start`
- **Request:**
  ```json
  {
    "session_id": "uuid"
  }
  ```
- **Response:**
  ```json
  {
    "session_status": "IN_PROGRESS",
    "first_question": "string"
  }
  ```

### 1.4 End Session
- **POST** `/api/session/end`
- **Request:**
  ```json
  {
    "session_id": "uuid"
  }
  ```
- **Response:**
  ```json
  {
    "status": "COMPLETED"
  }
  ```

### 1.5 Get Report
- **GET** `/api/session/{id}/report`
- **Response:**
  ```json
  {
    "overall_score": 85,
    "full_report_json": {
      "strengths": [...],
      "weaknesses": [...],
      "turn_analysis": [...]
    }
  }
  ```

---

## 2. Interview Operations (Turns)

### 2.1 STT Transcribe
- **POST** `/api/stt/transcribe`
- **Request:** `multipart/form-data` with:
  - `audio_file` (required)
  - `session_id` (optional)
  - `role_id` (optional)
  - `browser_interim` (optional, debug/UX context only)
  - `language` (optional, default `vi`)
- **Response:**
  ```json
  {
    "text": "Toi tung lam Next.js va FastAPI",
    "language": "vi",
    "source": "server",
    "is_final": true,
    "provider": "openai",
    "latency_ms": 842,
    "raw_text": "toi tung lam next js va fast api",
    "normalized_text": "Toi tung lam Next.js va FastAPI",
    "corrections": ["next js -> Next.js (1)", "fast api -> FastAPI (1)"],
    "prompt_version": "stt_prompt_v1"
  }
  ```

### 2.2 Next Turn
- **POST** `/api/interview/next-turn`
- **Request:**
  ```json
  {
    "session_id": "uuid",
    "turn_index": 1,
    "current_question": "string",
    "transcript_text": "string",
    "transcript_raw_text": "string (optional)",
    "stt_provider": "string (optional)",
    "stt_corrections": ["string"],
    "stt_input_quality": "low|medium|high (optional)",
    "stt_confidence": 0.92
  }
  ```
- **Response:**
  ```json
  {
    "assistant_text": "Great. Can you tell me more about...",
    "intent": "follow_up",
    "focus": "technical",
    "is_completed": false,
    "stage": "cv_probe",
    "question_type": "follow_up",
    "topic_id": "be_api",
    "depth_score": 0.6,
    "evidence_tags": ["HAS_API", "HAS_METRIC"],
    "depth_tags": ["RESULT", "METRIC"],
    "planner_decision": {},
    "llm_decision": {},
    "detected_issues": []
  }
  ```

### 2.3 Synthesize TTS
- **POST** `/api/tts`
- **Request:**
  ```json
  {
    "text": "string",
    "voice": "default",
    "output_type": "url"
  }
  ```
- **Response:**
  ```json
  {
    "audio_url": "string (url or data-uri)",
    "audio_base64": "string (optional)",
    "mime_type": "audio/wav",
    "sample_rate": 24000
  }
  ```

### 2.4 Avatar Session Start
- **POST** `/api/avatar/session/start`
- **Request:**
  ```json
  {
    "session_id": "uuid",
    "quality": "standard",
    "encoding": "pcm16",
    "sandbox": true
  }
  ```
- **Response:**
  ```json
  {
    "provider": "mock",
    "mode": "lite",
    "avatar_id": "licensed-pro",
    "external_session_id": "string",
    "ws_url": "wss://...",
    "expires_at": "2026-03-09T10:00:00Z",
    "livekit_room_url": "wss://livekit.example/ws",
    "livekit_room_name": "interview-abcd1234",
    "livekit_client_token": "string (optional)",
    "livekit_agent_token": "string (optional)",
    "token_source": "provider|self_managed|mock_provider",
    "connection_meta": {}
  }
  ```

### 2.5 Avatar Session End
- **POST** `/api/avatar/session/end`
- **Request:**
  ```json
  {
    "session_id": "uuid",
    "external_session_id": "string"
  }
  ```
- **Response:**
  ```json
  {
    "status": "ended"
  }
  ```

### 2.6 Realtime Session Start
- **POST** `/api/realtime/session/start`
- **Request:**
  ```json
  {
    "session_id": "uuid",
    "transport": "livekit_full"
  }
  ```
- **Response:**
  ```json
  {
    "transport": "livekit_full",
    "session_id": "uuid",
    "room_url": "wss://livekit.example/ws",
    "room_name": "interview-abcd1234",
    "livekit_client_token": "string",
    "candidate_identity": "candidate:uuid",
    "interviewer_identity": "ai_interviewer:uuid",
    "avatar_external_session_id": "string",
    "agent_status": "ready",
    "token_source": "provider|self_managed",
    "first_question": "string",
    "fallback_mode": null
  }
  ```

### 2.7 Realtime Session Stop
- **POST** `/api/realtime/session/stop`
- **Request:**
  ```json
  {
    "session_id": "uuid",
    "reason": "leave_page"
  }
  ```
- **Response:**
  ```json
  {
    "status": "stopped",
    "agent_status": "stopped",
    "avatar_status": "ended"
  }
  ```

### 2.8 Realtime Session State
- **GET** `/api/realtime/session/{id}/state`
- **Response:**
  ```json
  {
    "session_id": "uuid",
    "transport": "livekit_full",
    "room_url": "wss://livekit.example/ws",
    "room_name": "interview-abcd1234",
    "token_source": "provider",
    "candidate_identity": "candidate:uuid",
    "interviewer_identity": "ai_interviewer:uuid",
    "avatar_status": "ready",
    "agent_status": "listening",
    "agent_error": null,
    "agent_last_heartbeat_at": "2026-03-09T10:00:00Z"
  }
  ```
