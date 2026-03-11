from datetime import datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.adapters.repositories.sqlite_turn_repo import SQLiteTurnRepository
from app.db.base import Base
from app.db.models import TurnModel
from app.domain.entities.turn import Turn


def _build_repo():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(autocommit=False, autoflush=False, bind=engine)()
    return SQLiteTurnRepository(db), db


def test_sqlite_turn_repo_save_and_load_json_fields():
    repo, _ = _build_repo()
    turn = Turn(
        id="t1",
        session_id="s1",
        turn_index=0,
        question_text="Q",
        answer_transcript="A",
        assistant_text="N",
        intent="follow_up",
        focus="be_api",
        topic_id="be_api",
        stage="role_specific",
        question_type="follow_up",
        evidence_tags=["HAS_API", "HAS_RESULT"],
        depth_score=0.8,
        depth_tags=["RESULT"],
        stt_quality="high",
        stt_confidence=0.92,
        planner_decision={"stage": "role_specific"},
        llm_decision={"source": "llm"},
    )

    repo.save(turn)
    loaded = repo.get_by_id("t1")

    assert loaded is not None
    assert loaded.topic_id == "be_api"
    assert loaded.evidence_tags == ["HAS_API", "HAS_RESULT"]
    assert loaded.depth_score == 0.8
    assert loaded.planner_decision == {"stage": "role_specific"}
    assert loaded.llm_decision == {"source": "llm"}


def test_sqlite_turn_repo_backward_compat_with_null_json_fields():
    repo, db = _build_repo()
    db_turn = TurnModel(
        id="legacy1",
        session_id="s1",
        turn_index=1,
        question_text="Q2",
        answer_transcript="A2",
        assistant_text="N2",
        created_at=datetime.utcnow(),
    )
    db.add(db_turn)
    db.commit()

    loaded = repo.get_by_id("legacy1")
    assert loaded is not None
    assert loaded.evidence_tags == []
    assert loaded.depth_tags == []
    assert loaded.depth_score == 0.0
    assert loaded.planner_decision is None
