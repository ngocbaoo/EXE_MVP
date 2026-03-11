from app.application.usecases.build_stt_prompt import BuildSTTPromptUseCase
from app.core.domain_adaptation import DomainAdaptationService
from app.domain.entities.session import Session
from app.domain.enums import SessionStatus


def _build_session() -> Session:
    return Session(
        id="session-1",
        user_name="tester",
        role="software engineer",
        level="junior",
        language="vi",
        status=SessionStatus.CREATED,
        cv_profile_json={
            "skills": ["Python", "next js"],
            "projects": [{"name": "Interview Bot", "tech_stack": ["fast api", "docker"]}],
        },
    )


def test_normalize_transcript_applies_aliases():
    service = DomainAdaptationService()
    session = _build_session()
    terms = service.collect_session_terms(session=session)

    result = service.normalize_transcript("toi su dung next js va fast api", session_terms=terms)

    assert "Next.js" in result.normalized_text
    assert "FastAPI" in result.normalized_text
    assert any("next js" in correction for correction in result.corrections)
    assert any("fast api" in correction for correction in result.corrections)
    assert result.is_noise is False


def test_collect_session_terms_contains_cv_and_role_terms():
    service = DomainAdaptationService()
    session = _build_session()

    terms = service.collect_session_terms(session=session, max_terms=50)
    lowered_terms = {term.lower() for term in terms}

    assert "python" in lowered_terms
    assert "next js" in lowered_terms
    assert "fastapi" in lowered_terms
    assert "cv" in lowered_terms


def test_build_stt_prompt_includes_context_terms():
    service = DomainAdaptationService()
    prompt_builder = BuildSTTPromptUseCase(service)
    session = _build_session()

    prompt, version = prompt_builder.execute(
        session=session,
        role_hint="software engineer",
        language="vi",
        browser_interim="toi tung lam next js",
    )

    assert version == "stt_prompt_v1"
    assert "Vi tri ung tuyen: software engineer" in prompt
    assert "Goi y interim tu trinh duyet" in prompt
    assert "Tu khoa quan trong:" in prompt
