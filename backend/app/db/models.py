import datetime
import uuid

from sqlalchemy import Column, DateTime, Float, Integer, JSON, String, Text

from app.db.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class SessionModel(Base):
    __tablename__ = "sessions"

    id = Column(String, primary_key=True, default=generate_uuid)
    user_name = Column(String, nullable=False)
    role = Column(String, nullable=False)
    level = Column(String, nullable=False)
    language = Column(String, default="en")
    status = Column(String, nullable=False)
    max_turns = Column(Integer, default=7)
    current_turn = Column(Integer, default=0)
    cv_profile_json = Column(JSON, nullable=True)
    avatar_provider = Column(String, nullable=True)
    avatar_mode = Column(String, nullable=True)
    avatar_external_session_id = Column(String, nullable=True)
    avatar_status = Column(String, nullable=True)
    avatar_expires_at = Column(String, nullable=True)
    realtime_transport = Column(String, nullable=True)
    livekit_room_url = Column(String, nullable=True)
    livekit_room_name = Column(String, nullable=True)
    livekit_token_source = Column(String, nullable=True)
    candidate_identity = Column(String, nullable=True)
    interviewer_identity = Column(String, nullable=True)
    agent_runtime_status = Column(String, nullable=True)
    agent_runtime_error = Column(Text, nullable=True)
    agent_last_heartbeat_at = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)


class TurnModel(Base):
    __tablename__ = "turns"

    id = Column(String, primary_key=True, default=generate_uuid)
    session_id = Column(String, nullable=False)
    turn_index = Column(Integer, nullable=False)
    question_text = Column(Text, nullable=False)
    answer_transcript = Column(Text, nullable=True)
    assistant_text = Column(Text, nullable=True)
    intent = Column(String, nullable=True)
    focus = Column(String, nullable=True)
    topic_id = Column(String, nullable=True)
    stage = Column(String, nullable=True)
    question_type = Column(String, nullable=True)
    evidence_tags = Column(Text, nullable=True)
    depth_score = Column(Float, nullable=False, default=0.0)
    depth_tags = Column(Text, nullable=True)
    stt_quality = Column(String, nullable=True)
    stt_confidence = Column(Float, nullable=True)
    planner_decision = Column(Text, nullable=True)
    llm_decision = Column(Text, nullable=True)
    user_audio_path = Column(String, nullable=True)
    tts_audio_path = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class ReportModel(Base):
    __tablename__ = "reports"

    id = Column(String, primary_key=True, default=generate_uuid)
    session_id = Column(String, nullable=False)
    overall_score = Column(Integer, nullable=False)
    full_report_json = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
