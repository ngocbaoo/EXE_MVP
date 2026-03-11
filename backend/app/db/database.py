from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.exc import OperationalError
from app.db.base import Base
import os
from pathlib import Path

DEFAULT_DB_PATH = (Path(__file__).resolve().parents[2] / "mvp.db").as_posix()
DB_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH}")

def _build_engine(db_url: str):
    connect_args = {"check_same_thread": False} if "sqlite" in db_url else {}
    engine_kwargs = {}
    if db_url in {"sqlite://", "sqlite:///:memory:"}:
        # Keep one shared in-memory DB across all sessions for demo stability.
        engine_kwargs["poolclass"] = StaticPool
    return create_engine(db_url, connect_args=connect_args, **engine_kwargs)


def _rebind_engine(db_url: str):
    global engine, SessionLocal
    engine = _build_engine(db_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


engine = _build_engine(DB_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

TURN_TABLE_COLUMNS = {
    "topic_id": "TEXT",
    "stage": "TEXT",
    "question_type": "TEXT",
    "evidence_tags": "TEXT",
    "depth_score": "REAL NOT NULL DEFAULT 0.0",
    "depth_tags": "TEXT",
    "stt_quality": "TEXT",
    "stt_confidence": "REAL",
    "planner_decision": "TEXT",
    "llm_decision": "TEXT",
}

SESSION_TABLE_COLUMNS = {
    "avatar_provider": "TEXT",
    "avatar_mode": "TEXT",
    "avatar_external_session_id": "TEXT",
    "avatar_status": "TEXT",
    "avatar_expires_at": "TEXT",
    "realtime_transport": "TEXT",
    "livekit_room_url": "TEXT",
    "livekit_room_name": "TEXT",
    "livekit_token_source": "TEXT",
    "candidate_identity": "TEXT",
    "interviewer_identity": "TEXT",
    "agent_runtime_status": "TEXT",
    "agent_runtime_error": "TEXT",
    "agent_last_heartbeat_at": "TEXT",
}


def ensure_schema():
    # Additive schema migration for SQLite only.
    with engine.begin() as conn:
        if conn.dialect.name != "sqlite":
            return

        turn_columns = conn.exec_driver_sql("PRAGMA table_info(turns)").fetchall()
        turn_existing = {str(column[1]).lower() for column in turn_columns}
        for name, ddl in TURN_TABLE_COLUMNS.items():
            if name.lower() in turn_existing:
                continue
            conn.exec_driver_sql(f"ALTER TABLE turns ADD COLUMN {name} {ddl}")

        session_columns = conn.exec_driver_sql("PRAGMA table_info(sessions)").fetchall()
        session_existing = {str(column[1]).lower() for column in session_columns}
        for name, ddl in SESSION_TABLE_COLUMNS.items():
            if name.lower() in session_existing:
                continue
            conn.exec_driver_sql(f"ALTER TABLE sessions ADD COLUMN {name} {ddl}")

def init_db():
    from app.db import models
    try:
        Base.metadata.create_all(bind=engine)
        ensure_schema()
    except OperationalError:
        # Some environments block SQLite file writes. Fallback to in-memory for MVP demo flow.
        _rebind_engine("sqlite://")
        Base.metadata.create_all(bind=engine)
        ensure_schema()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
