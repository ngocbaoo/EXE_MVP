from app.core.guardrails import fallback_question


def test_fallback_question_hr_cv_probe_prefers_experience_wording():
    question = fallback_question("cv_probe", "llm_error", role="HR", evidence_unit="experience")
    assert "kinh nghiem" in question.lower()
    assert "du an" not in question.lower()


def test_fallback_question_marketing_cv_probe_prefers_campaign_case_wording():
    question = fallback_question("cv_probe", "llm_error", role="Marketing", evidence_unit="campaign_case")
    assert "campaign" in question.lower()
    assert "du an" not in question.lower()

