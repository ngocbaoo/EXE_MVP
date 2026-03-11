from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.adapters.repositories.sqlite_session_repo import SQLiteSessionRepository
from app.db.base import Base
from app.domain.entities.session import Session
from app.domain.enums import SessionStatus


def _build_repo():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(autocommit=False, autoflush=False, bind=engine)()
    return SQLiteSessionRepository(db), db


def test_sqlite_session_repo_save_and_load_avatar_fields():
    repo, _ = _build_repo()
    session = Session(
        id="s-avatar-repo",
        user_name="QA",
        role="Marketing",
        level="junior",
        language="vi",
        status=SessionStatus.IN_PROGRESS,
        avatar_provider="liveavatar",
        avatar_mode="lite",
        avatar_external_session_id="ext-123",
        avatar_status="ready",
        avatar_expires_at="2026-03-09T10:00:00Z",
        realtime_transport="livekit_full",
        livekit_room_url="wss://livekit.example/ws",
        livekit_room_name="room-a",
        livekit_token_source="provider",
        candidate_identity="candidate:s-avatar-repo",
        interviewer_identity="ai_interviewer",
        agent_runtime_status="ready",
        agent_runtime_error=None,
        agent_last_heartbeat_at="2026-03-09T10:01:00Z",
    )

    repo.save(session)
    loaded = repo.get_by_id("s-avatar-repo")

    assert loaded is not None
    assert loaded.avatar_provider == "liveavatar"
    assert loaded.avatar_mode == "lite"
    assert loaded.avatar_external_session_id == "ext-123"
    assert loaded.avatar_status == "ready"
    assert loaded.avatar_expires_at == "2026-03-09T10:00:00Z"
    assert loaded.realtime_transport == "livekit_full"
    assert loaded.livekit_room_url == "wss://livekit.example/ws"
    assert loaded.livekit_room_name == "room-a"
    assert loaded.livekit_token_source == "provider"
    assert loaded.candidate_identity == "candidate:s-avatar-repo"
    assert loaded.interviewer_identity == "ai_interviewer"
    assert loaded.agent_runtime_status == "ready"
    assert loaded.agent_last_heartbeat_at == "2026-03-09T10:01:00Z"


def test_sqlite_session_repo_backward_compat_missing_avatar_columns():
    repo, db = _build_repo()
    db.execute(
        text(
            """
            INSERT INTO sessions (
              id, user_name, role, level, language, status, max_turns, current_turn, cv_profile_json
            )
            VALUES (
              :id, :user_name, :role, :level, :language, :status, :max_turns, :current_turn, :cv_profile_json
            )
            """
        ),
        {
            "id": "legacy-session",
            "user_name": "Legacy",
            "role": "Backend",
            "level": "junior",
            "language": "vi",
            "status": "IN_PROGRESS",
            "max_turns": 7,
            "current_turn": 0,
            "cv_profile_json": None,
        },
    )
    db.commit()

    loaded = repo.get_by_id("legacy-session")
    assert loaded is not None
    assert loaded.avatar_provider is None
    assert loaded.avatar_external_session_id is None
