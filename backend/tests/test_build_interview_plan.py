from app.application.usecases.build_interview_plan import BuildInterviewPlanUseCase
from app.domain.entities.session import Session
from app.domain.entities.turn import Turn
from app.domain.enums import SessionStatus


def _build_session(current_turn: int = 0, max_turns: int = 7) -> Session:
    return Session(
        id="s-plan",
        user_name="QA",
        role="Backend",
        level="junior",
        language="vi",
        status=SessionStatus.IN_PROGRESS,
        max_turns=max_turns,
        current_turn=current_turn,
    )


def _turn(index: int, topic_id: str, *, evidence_counted: bool = True, depth_score: float = 0.7) -> Turn:
    topic_tag_map = {
        "be_api": "HAS_API",
        "be_db": "HAS_SQL",
        "be_scaling": "HAS_TRADEOFF",
        "be_reliability": "HAS_TESTING",
        "be_ownership": "HAS_STAKEHOLDER",
    }
    tag = topic_tag_map.get(topic_id, "HAS_PROJECT")
    return Turn(
        id=f"t-{index}",
        session_id="s-plan",
        turn_index=index,
        question_text=f"Q{index}",
        answer_transcript=f"A{index}",
        assistant_text=f"F{index}",
        topic_id=topic_id,
        focus=topic_id,
        intent="follow_up" if evidence_counted else "clarification",
        evidence_tags=[tag] if evidence_counted else [],
        depth_score=depth_score,
        stt_quality="high" if evidence_counted else "low",
    )


def test_plan_keeps_topic_when_not_covered():
    use_case = BuildInterviewPlanUseCase()
    session = _build_session(current_turn=2, max_turns=7)
    turns = [
        _turn(0, "be_api", evidence_counted=True, depth_score=0.4),  # under junior threshold 0.65
        _turn(1, "be_api", evidence_counted=True, depth_score=0.5),
    ]
    plan = use_case.execute(session=session, turns=turns, user_intent="answer")

    assert plan["topic_id"] == "be_api"
    assert plan["should_change_topic"] is False
    assert plan["current_topic_covered"] is False


def test_plan_transitions_when_topic_is_covered():
    use_case = BuildInterviewPlanUseCase()
    session = _build_session(current_turn=3, max_turns=7)
    turns = [
        _turn(0, "be_api", evidence_counted=True, depth_score=0.8),
        _turn(1, "be_api", evidence_counted=True, depth_score=0.9),
        _turn(2, "be_api", evidence_counted=True, depth_score=0.8),
    ]
    plan = use_case.execute(session=session, turns=turns, user_intent="answer")

    assert plan["current_topic_covered"] is True
    assert plan["should_change_topic"] is True
    assert plan["question_type"] == "topic_transition"
    assert plan["topic_id"] != "be_api"


def test_plan_moves_to_closing_and_recommends_end_on_hard_cap():
    use_case = BuildInterviewPlanUseCase()
    session = _build_session(current_turn=6, max_turns=7)
    turns = [
        _turn(0, "be_api", evidence_counted=True, depth_score=0.9),
        _turn(1, "be_db", evidence_counted=True, depth_score=0.9),
        _turn(2, "be_scaling", evidence_counted=True, depth_score=0.9),
        _turn(3, "be_reliability", evidence_counted=True, depth_score=0.9),
        _turn(4, "be_ownership", evidence_counted=True, depth_score=0.9),
        _turn(5, "candidate_questions", evidence_counted=False, depth_score=0.0),
    ]
    plan = use_case.execute(session=session, turns=turns, user_intent="answer")

    assert plan["stage"] == "closing"
    assert plan["topic_id"] == "candidate_questions"
    assert plan["should_end_recommended"] is True
