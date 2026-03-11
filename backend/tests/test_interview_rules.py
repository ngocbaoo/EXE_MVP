from app.domain.rules import InterviewRules


def test_resolve_level_profile_intern_defaults():
    profile = InterviewRules.resolve_level_profile("intern")
    assert profile["min_evidence_count"] == 1
    assert profile["depth_threshold"] == 0.45
    assert profile["hard_cap"] == 5


def test_resolve_hard_cap_by_level():
    assert InterviewRules.resolve_hard_cap("intern") == 5
    assert InterviewRules.resolve_hard_cap("fresher") == 6
    assert InterviewRules.resolve_hard_cap("junior") == 7
    assert InterviewRules.resolve_hard_cap("unknown") == 7


def test_resolve_topic_threshold_with_role_kb_override():
    role_kb = {
        "roles": {
            "backend": {
                "levels": {
                    "junior": {
                        "topic_thresholds": {
                            "min_evidence_count": 3,
                            "depth_threshold": 0.77,
                        },
                        "agenda": [
                            {
                                "topic_id": "be_api",
                                "min_evidence_count": 4,
                                "depth_threshold": 0.9,
                            }
                        ],
                    }
                }
            }
        }
    }
    threshold = InterviewRules.resolve_topic_threshold(
        role="backend",
        level="junior",
        topic_id="be_api",
        role_kb=role_kb,
    )
    assert threshold["min_evidence_count"] == 4
    assert threshold["depth_threshold"] == 0.9
