from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class CVExperienceItem(BaseModel):
    company: Optional[str] = None
    title: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    highlights: List[str] = Field(default_factory=list)


class CVProjectItem(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    tech_stack: List[str] = Field(default_factory=list)
    impact: Optional[str] = None
    highlights: List[str] = Field(default_factory=list)


class CVCampaignItem(BaseModel):
    name: Optional[str] = None
    channels: List[str] = Field(default_factory=list)
    budget: Optional[str] = None
    kpis: List[str] = Field(default_factory=list)
    impact: Optional[str] = None
    highlights: List[str] = Field(default_factory=list)


class CVHiringCycleItem(BaseModel):
    scope: Optional[str] = None
    channels: List[str] = Field(default_factory=list)
    volume: Optional[str] = None
    time_to_fill: Optional[str] = None
    offer_acceptance_rate: Optional[str] = None
    highlights: List[str] = Field(default_factory=list)


class CVSituationalCaseItem(BaseModel):
    situation: Optional[str] = None
    action: Optional[str] = None
    result: Optional[str] = None
    highlights: List[str] = Field(default_factory=list)


class CVEducationItem(BaseModel):
    school: Optional[str] = None
    degree: Optional[str] = None
    major: Optional[str] = None
    graduation_year: Optional[str] = None


class CVProfile(BaseModel):
    # Legacy fields kept for backward compatibility with existing flow.
    skills: List[str] = Field(default_factory=list)
    experience_years: int = 0
    summary: str = ""

    # Structured extraction output.
    candidate_summary: str = ""
    experience: List[CVExperienceItem] = Field(default_factory=list)
    projects: List[CVProjectItem] = Field(default_factory=list)
    campaigns: List[CVCampaignItem] = Field(default_factory=list)
    hiring_cycles: List[CVHiringCycleItem] = Field(default_factory=list)
    situational_cases: List[CVSituationalCaseItem] = Field(default_factory=list)
    education: List[CVEducationItem] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    evidence_unit: Optional[str] = None
    strength_signals: List[str] = Field(default_factory=list)
    risk_points: List[str] = Field(default_factory=list)
    probe_questions: List[str] = Field(default_factory=list)
    parse_status: Literal["ok", "partial", "failed"] = "ok"
    parse_warnings: List[str] = Field(default_factory=list)
    sections: Dict[str, str] = Field(default_factory=dict)
    raw_text_preview: Optional[str] = None


class CVUploadResponse(BaseModel):
    cv_profile: CVProfile
