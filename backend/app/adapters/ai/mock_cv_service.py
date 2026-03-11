from app.ports.cv_service import CVServicePort
from app.schemas.cv import CVProfile
from app.core.role_mapping import detect_role_family
from typing import Optional

class MockCVService(CVServicePort):
    def extract_cv_profile(
        self,
        *,
        file_bytes: bytes,
        file_name: str,
        role: str,
        level: str,
        manual_text: Optional[str] = None,
    ) -> CVProfile:
        preview = (manual_text or file_bytes.decode("utf-8", errors="ignore"))[:300]
        role_family = detect_role_family(role or "")
        if role_family == "hr":
            return CVProfile(
                skills=["Recruitment", "Candidate Sourcing", "Interviewing"],
                experience_years=1,
                summary=f"Mocked CV Profile for {role} at {level} level.",
                candidate_summary=f"Mocked CV Profile for {role} at {level} level.",
                hiring_cycles=[{"scope": "Campus hiring batch", "channels": ["LinkedIn", "Referral"]}],
                situational_cases=[{"situation": "Hiring manager pushback on shortlist"}],
                evidence_unit="experience",
                strength_signals=["Has recruitment process awareness"],
                risk_points=["Need clearer hiring metrics evidence"],
                probe_questions=[
                    "Walk me through one recruitment case from sourcing to offer.",
                    "How did you handle stakeholder disagreement during hiring?",
                ],
                parse_status="ok",
                parse_warnings=[],
                sections={"summary": preview},
                raw_text_preview=preview,
            )
        if role_family == "marketing":
            return CVProfile(
                skills=["Performance Marketing", "Google Ads", "Facebook Ads"],
                experience_years=1,
                summary=f"Mocked CV Profile for {role} at {level} level.",
                candidate_summary=f"Mocked CV Profile for {role} at {level} level.",
                campaigns=[{"name": "Lead gen campaign", "channels": ["Google Ads"], "kpis": ["CTR 2.1%"]}],
                situational_cases=[{"situation": "Campaign underperformed after week 1"}],
                evidence_unit="campaign_case",
                strength_signals=["Has campaign execution evidence"],
                risk_points=["Need deeper KPI impact explanation"],
                probe_questions=[
                    "Describe one campaign from setup to optimization.",
                    "How did you decide channel budget allocation?",
                ],
                parse_status="ok",
                parse_warnings=[],
                sections={"summary": preview},
                raw_text_preview=preview,
            )
        return CVProfile(
            skills=["Python", "System Design", "FastAPI"],
            experience_years=5,
            summary=f"Mocked CV Profile for {role} at {level} level.",
            candidate_summary=f"Mocked CV Profile for {role} at {level} level.",
            strength_signals=["Has relevant backend skills"],
            risk_points=["Need deeper project evidence"],
            probe_questions=[
                "Can you describe one backend project end-to-end?",
                "What trade-offs did you make in your API design?",
            ],
            parse_status="ok",
            parse_warnings=[],
            sections={
                "summary": preview,
            },
            raw_text_preview=preview,
        )
