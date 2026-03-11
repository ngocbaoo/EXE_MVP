from app.core.evidence_extractor import extract_evidence_profile, suggest_topic_from_agenda


def test_extract_evidence_profile_detects_required_signals():
    role_kb = {
        "depth_signal_definitions": {
            "HAS_PROJECT": {"weight": 0.2, "patterns": ["project", "du an"]},
            "HAS_METRIC": {"weight": 0.2, "patterns": ["%", "latency"]},
            "HAS_TOOL": {"weight": 0.2, "patterns": ["python", "sql"]},
            "HAS_TRADEOFF": {"weight": 0.2, "patterns": ["trade-off"]},
            "HAS_RESULT": {"weight": 0.2, "patterns": ["improved"]},
            "HAS_REFLECTION": {"weight": 0.2, "patterns": ["learned"]},
        }
    }
    result = extract_evidence_profile(
        transcript_text="In my project, I used Python, improved latency by 30%, trade-off speed, and learned a lot.",
        role_kb=role_kb,
        cv_profile={"projects": [{"name": "Interview Bot"}]},
    )

    assert "HAS_PROJECT" in result["evidence_tags"]
    assert "HAS_TOOL" in result["evidence_tags"]
    assert "HAS_METRIC" in result["evidence_tags"]
    assert "HAS_TRADEOFF" in result["evidence_tags"]
    assert "HAS_RESULT" in result["evidence_tags"]
    assert "HAS_REFLECTION" in result["evidence_tags"]
    assert 0.0 <= result["depth_score"] <= 1.0


def test_extract_evidence_profile_clamps_depth_score():
    role_kb = {
        "depth_signal_definitions": {
            "HAS_A": {"weight": 0.5, "patterns": ["a"]},
            "HAS_B": {"weight": 0.5, "patterns": ["b"]},
            "HAS_C": {"weight": 0.5, "patterns": ["c"]},
        }
    }
    result = extract_evidence_profile(
        transcript_text="a b c",
        role_kb=role_kb,
        cv_profile={},
    )
    assert result["depth_score"] == 1.0


def test_suggest_topic_from_agenda_uses_signal_overlap():
    agenda = [
        {"topic_id": "topic_a", "weight": 1, "depth_signals": ["HAS_TOOL"]},
        {"topic_id": "topic_b", "weight": 2, "depth_signals": ["HAS_METRIC"]},
    ]
    topic_id = suggest_topic_from_agenda(
        agenda=agenda,
        evidence_tags=["HAS_METRIC"],
        default_topic_id="topic_a",
    )
    assert topic_id == "topic_b"


def test_extract_evidence_profile_marketing_business_tags_and_aliases():
    role_kb = {
        "depth_signal_definitions": {
            "HAS_CAMPAIGN_KPIS": {"weight": 0.2, "patterns": ["roas", "ctr", "cpa"]},
            "HAS_CHANNEL_MIX": {"weight": 0.2, "patterns": ["facebook ads", "google ads"]},
            "HAS_BUDGET_ALLOCATION": {"weight": 0.2, "patterns": ["budget", "phan bo ngan sach"]},
            "HAS_EXPERIMENTATION": {"weight": 0.2, "patterns": ["a/b test"]},
            "HAS_MARKETING_EXPERIENCE": {"weight": 0.2, "patterns": ["performance marketing"]},
            "HAS_EXPERIENCE": {"weight": 0.2, "patterns": ["kinh nghiem"]},
            "HAS_CAMPAIGN": {"weight": 0.2, "patterns": ["campaign"]},
            "HAS_METRIC": {"weight": 0.2, "patterns": ["kpi"]},
            "HAS_TOOL": {"weight": 0.2, "patterns": ["ads"]},
            "HAS_TRADEOFF": {"weight": 0.2, "patterns": ["trade-off"]},
        }
    }
    result = extract_evidence_profile(
        transcript_text="Em chay performance marketing, scale Facebook Ads + Google Ads, ROAS 4.2, CTR 2.8, split budget 70/30 va A/B test creative.",
        role_kb=role_kb,
        cv_profile={"experience": [{"title": "Marketing Executive"}]},
        role="marketing",
    )

    assert "HAS_CAMPAIGN_KPIS" in result["evidence_tags"]
    assert "HAS_BUDGET_ALLOCATION" in result["evidence_tags"]
    assert "HAS_EXPERIMENTATION" in result["evidence_tags"]
    # Alias to keep planner-compatible core tags.
    assert "HAS_METRIC" in result["evidence_tags"]
    assert "HAS_TRADEOFF" in result["evidence_tags"]
    assert "CAMPAIGN" in result["depth_tags"]


def test_extract_evidence_profile_hr_conflict_and_experience_tags():
    role_kb = {
        "depth_signal_definitions": {
            "HAS_HR_EXPERIENCE": {"weight": 0.2, "patterns": ["recruitment", "tuyen dung"]},
            "HAS_CONFLICT_RESOLUTION": {"weight": 0.2, "patterns": ["xung dot", "pushback"]},
            "HAS_CANDIDATE_EXPERIENCE": {"weight": 0.2, "patterns": ["candidate experience", "ung vien"]},
            "HAS_FULL_CYCLE": {"weight": 0.2, "patterns": ["full cycle"]},
            "HAS_STAKEHOLDER": {"weight": 0.2, "patterns": ["hiring manager"]},
            "HAS_TRADEOFF": {"weight": 0.2, "patterns": ["trade-off"]},
            "HAS_EXPERIENCE": {"weight": 0.2, "patterns": ["kinh nghiem"]},
            "HAS_RESULT": {"weight": 0.2, "patterns": ["ket qua"]},
        }
    }
    result = extract_evidence_profile(
        transcript_text="Em co kinh nghiem full cycle recruitment, tung xu ly xung dot voi hiring manager ve salary band va giu candidate experience tot.",
        role_kb=role_kb,
        cv_profile={"experience": [{"title": "Talent Acquisition Intern"}]},
        role="hr",
    )

    assert "HAS_HR_EXPERIENCE" in result["evidence_tags"]
    assert "HAS_CONFLICT_RESOLUTION" in result["evidence_tags"]
    assert "HAS_CANDIDATE_EXPERIENCE" in result["evidence_tags"]
    assert "HAS_STAKEHOLDER" in result["evidence_tags"]
    assert "EXPERIENCE" in result["depth_tags"]
