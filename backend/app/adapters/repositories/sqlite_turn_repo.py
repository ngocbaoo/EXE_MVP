import json
from typing import Any, List, Optional

from sqlalchemy.orm import Session as DbSession

from app.db.models import TurnModel
from app.domain.entities.turn import Turn
from app.ports.repositories import TurnRepositoryPort


def _dump_json(value: Any) -> Optional[str]:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False)


def _load_json_list(raw: Optional[str]) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except Exception:
        return []
    if not isinstance(parsed, list):
        return []
    return [str(item) for item in parsed if isinstance(item, (str, int, float))]


def _load_json_dict(raw: Optional[str]) -> Optional[dict[str, Any]]:
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
    except Exception:
        return None
    return parsed if isinstance(parsed, dict) else None


class SQLiteTurnRepository(TurnRepositoryPort):
    def __init__(self, db: DbSession):
        self.db = db

    def save(self, turn: Turn) -> Turn:
        db_turn = self.db.query(TurnModel).filter(TurnModel.id == turn.id).first()
        payload = {
            "session_id": turn.session_id,
            "turn_index": turn.turn_index,
            "question_text": turn.question_text,
            "answer_transcript": turn.answer_transcript,
            "assistant_text": turn.assistant_text,
            "intent": turn.intent,
            "focus": turn.focus,
            "topic_id": turn.topic_id,
            "stage": turn.stage,
            "question_type": turn.question_type,
            "evidence_tags": _dump_json(turn.evidence_tags),
            "depth_score": float(turn.depth_score or 0.0),
            "depth_tags": _dump_json(turn.depth_tags),
            "stt_quality": turn.stt_quality,
            "stt_confidence": turn.stt_confidence,
            "planner_decision": _dump_json(turn.planner_decision),
            "llm_decision": _dump_json(turn.llm_decision),
            "user_audio_path": turn.user_audio_path,
            "tts_audio_path": turn.tts_audio_path,
            "created_at": turn.created_at,
        }
        if not db_turn:
            db_turn = TurnModel(id=turn.id, **payload)
            self.db.add(db_turn)
        else:
            for key, value in payload.items():
                setattr(db_turn, key, value)

        self.db.commit()
        return turn

    def _to_entity(self, db_turn: TurnModel) -> Turn:
        return Turn(
            id=db_turn.id,
            session_id=db_turn.session_id,
            turn_index=db_turn.turn_index,
            question_text=db_turn.question_text,
            answer_transcript=db_turn.answer_transcript,
            assistant_text=db_turn.assistant_text,
            intent=db_turn.intent,
            focus=db_turn.focus,
            topic_id=getattr(db_turn, "topic_id", None),
            stage=getattr(db_turn, "stage", None),
            question_type=getattr(db_turn, "question_type", None),
            evidence_tags=_load_json_list(getattr(db_turn, "evidence_tags", None)),
            depth_score=float(getattr(db_turn, "depth_score", 0.0) or 0.0),
            depth_tags=_load_json_list(getattr(db_turn, "depth_tags", None)),
            stt_quality=getattr(db_turn, "stt_quality", None),
            stt_confidence=getattr(db_turn, "stt_confidence", None),
            planner_decision=_load_json_dict(getattr(db_turn, "planner_decision", None)),
            llm_decision=_load_json_dict(getattr(db_turn, "llm_decision", None)),
            user_audio_path=db_turn.user_audio_path,
            tts_audio_path=db_turn.tts_audio_path,
            created_at=db_turn.created_at,
        )

    def get_by_id(self, turn_id: str) -> Optional[Turn]:
        db_turn = self.db.query(TurnModel).filter(TurnModel.id == turn_id).first()
        if not db_turn:
            return None
        return self._to_entity(db_turn)

    def get_by_session_and_index(self, session_id: str, turn_index: int) -> Optional[Turn]:
        db_turn = self.db.query(TurnModel).filter(
            TurnModel.session_id == session_id,
            TurnModel.turn_index == turn_index,
        ).first()
        if not db_turn:
            return None
        return self._to_entity(db_turn)

    def list_by_session(self, session_id: str) -> List[Turn]:
        db_turns = (
            self.db.query(TurnModel)
            .filter(TurnModel.session_id == session_id)
            .order_by(TurnModel.turn_index.asc(), TurnModel.created_at.asc())
            .all()
        )
        return [self._to_entity(db_turn) for db_turn in db_turns]
