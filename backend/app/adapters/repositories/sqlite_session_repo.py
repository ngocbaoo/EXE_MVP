from sqlalchemy.orm import Session as DbSession
from typing import Optional
from app.domain.entities.session import Session
from app.domain.enums import SessionStatus
from app.db.models import SessionModel
from app.ports.repositories import SessionRepositoryPort

class SQLiteSessionRepository(SessionRepositoryPort):
    def __init__(self, db: DbSession):
        self.db = db

    def save(self, session: Session) -> Session:
        db_session = self.db.query(SessionModel).filter(SessionModel.id == session.id).first()
        if not db_session:
            db_session = SessionModel(
                id=session.id,
                user_name=session.user_name,
                role=session.role,
                level=session.level,
                language=session.language,
                status=session.status.value,
                max_turns=session.max_turns,
                current_turn=session.current_turn,
                cv_profile_json=session.cv_profile_json,
                avatar_provider=session.avatar_provider,
                avatar_mode=session.avatar_mode,
                avatar_external_session_id=session.avatar_external_session_id,
                avatar_status=session.avatar_status,
                avatar_expires_at=session.avatar_expires_at,
                realtime_transport=session.realtime_transport,
                livekit_room_url=session.livekit_room_url,
                livekit_room_name=session.livekit_room_name,
                livekit_token_source=session.livekit_token_source,
                candidate_identity=session.candidate_identity,
                interviewer_identity=session.interviewer_identity,
                agent_runtime_status=session.agent_runtime_status,
                agent_runtime_error=session.agent_runtime_error,
                agent_last_heartbeat_at=session.agent_last_heartbeat_at,
                created_at=session.created_at,
                updated_at=session.updated_at
            )
            self.db.add(db_session)
        else:
            db_session.status = session.status.value
            db_session.max_turns = session.max_turns
            db_session.current_turn = session.current_turn
            db_session.cv_profile_json = session.cv_profile_json
            db_session.avatar_provider = session.avatar_provider
            db_session.avatar_mode = session.avatar_mode
            db_session.avatar_external_session_id = session.avatar_external_session_id
            db_session.avatar_status = session.avatar_status
            db_session.avatar_expires_at = session.avatar_expires_at
            db_session.realtime_transport = session.realtime_transport
            db_session.livekit_room_url = session.livekit_room_url
            db_session.livekit_room_name = session.livekit_room_name
            db_session.livekit_token_source = session.livekit_token_source
            db_session.candidate_identity = session.candidate_identity
            db_session.interviewer_identity = session.interviewer_identity
            db_session.agent_runtime_status = session.agent_runtime_status
            db_session.agent_runtime_error = session.agent_runtime_error
            db_session.agent_last_heartbeat_at = session.agent_last_heartbeat_at
            db_session.updated_at = session.updated_at

        self.db.commit()
        return session

    def get_by_id(self, session_id: str) -> Optional[Session]:
        db_session = self.db.query(SessionModel).filter(SessionModel.id == session_id).first()
        if not db_session:
            return None
        return Session(
            id=db_session.id,
            user_name=db_session.user_name,
            role=db_session.role,
            level=db_session.level,
            language=db_session.language,
            status=SessionStatus(db_session.status),
            max_turns=db_session.max_turns,
            current_turn=db_session.current_turn,
            cv_profile_json=db_session.cv_profile_json,
            avatar_provider=getattr(db_session, "avatar_provider", None),
            avatar_mode=getattr(db_session, "avatar_mode", None),
            avatar_external_session_id=getattr(db_session, "avatar_external_session_id", None),
            avatar_status=getattr(db_session, "avatar_status", None),
            avatar_expires_at=getattr(db_session, "avatar_expires_at", None),
            realtime_transport=getattr(db_session, "realtime_transport", None),
            livekit_room_url=getattr(db_session, "livekit_room_url", None),
            livekit_room_name=getattr(db_session, "livekit_room_name", None),
            livekit_token_source=getattr(db_session, "livekit_token_source", None),
            candidate_identity=getattr(db_session, "candidate_identity", None),
            interviewer_identity=getattr(db_session, "interviewer_identity", None),
            agent_runtime_status=getattr(db_session, "agent_runtime_status", None),
            agent_runtime_error=getattr(db_session, "agent_runtime_error", None),
            agent_last_heartbeat_at=getattr(db_session, "agent_last_heartbeat_at", None),
            created_at=db_session.created_at,
            updated_at=db_session.updated_at
        )
