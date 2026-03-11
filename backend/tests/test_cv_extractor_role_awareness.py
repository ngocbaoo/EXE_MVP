from app.adapters.ai.openai_cv_service import OpenAICVService


def _build_service() -> OpenAICVService:
    # Use rule-based path in tests (no network/API dependency).
    return OpenAICVService(api_key=None)


def test_marketing_cv_extract_prefers_campaign_case_evidence():
    service = _build_service()
    profile = service.extract_cv_profile(
        file_bytes=b"",
        file_name="cv.txt",
        role="Marketing",
        level="fresher",
        manual_text="""
        KINH NGHIEM
        Performance Marketing Executive - ABC
        - Quan ly Facebook Ads + Google Ads cho e-commerce.
        - KPI: ROAS 4.2, CTR 2.8%, CAC giam 15%.
        - Toi uu budget theo kenh va A/B test creative.
        """,
    )

    assert profile.evidence_unit == "campaign_case"
    assert len(profile.campaigns) >= 1
    assert len(profile.projects) == 0
    assert any("campaign" in question.lower() or "kpi" in question.lower() for question in profile.probe_questions)
    assert all("project section" not in risk.lower() for risk in profile.risk_points)


def test_hr_cv_extract_prefers_experience_and_situational_evidence():
    service = _build_service()
    profile = service.extract_cv_profile(
        file_bytes=b"",
        file_name="cv.txt",
        role="HR",
        level="fresher",
        manual_text="""
        KINH NGHIEM TUYEN DUNG
        Talent Acquisition Intern - XYZ
        - Full cycle recruitment cho 15 vi tri.
        - Sourcing LinkedIn, VietnamWorks va campus hiring.
        - Time-to-fill trung binh 21 ngay, offer acceptance 78%.
        - Xu ly xung dot voi hiring manager ve salary band.
        """,
    )

    assert profile.evidence_unit == "experience"
    assert len(profile.hiring_cycles) >= 1
    assert len(profile.projects) == 0
    assert any(
        ("recruitment" in question.lower()) or ("hiring manager" in question.lower())
        for question in profile.probe_questions
    )
    assert all("project section" not in risk.lower() for risk in profile.risk_points)

