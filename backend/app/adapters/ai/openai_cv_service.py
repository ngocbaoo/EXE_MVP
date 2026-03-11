import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.core.role_mapping import detect_role_family
from app.ports.cv_service import CVServicePort
from app.schemas.cv import (
    CVCampaignItem,
    CVEducationItem,
    CVExperienceItem,
    CVHiringCycleItem,
    CVProfile,
    CVProjectItem,
    CVSituationalCaseItem,
)
from app.utils.file_extract import extract_text_from_file
from app.utils.section_splitter import split_sections
from app.utils.text_normalize import normalize_cv_text


SKILL_MAP_PATH = Path(__file__).resolve().parents[2] / "data" / "skill_normalization.json"
MAX_CV_TEXT_FOR_LLM = 24000

MARKETING_CHANNEL_PATTERNS = {
    "Facebook Ads": r"\b(meta|facebook)\s*ads?\b",
    "Google Ads": r"\bgoogle\s*ads?\b",
    "TikTok Ads": r"\btiktok\s*ads?\b",
    "Zalo Ads": r"\bzalo\s*ads?\b",
    "LinkedIn Ads": r"\blinkedin\s*ads?\b",
    "SEO": r"\bseo\b",
    "Email": r"\bemail\b",
}

HR_CHANNEL_PATTERNS = {
    "LinkedIn": r"\blinkedin\b",
    "Facebook Group": r"\bfacebook\s*(group|community)\b",
    "Job Board": r"\b(vietnamworks|itviec|topcv|careerbuilder)\b",
    "Referral": r"\breferral\b",
    "Campus": r"\b(campus|career fair|job fair)\b",
}


def _load_skill_map() -> Dict[str, str]:
    with open(SKILL_MAP_PATH, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return {str(k).strip().lower(): str(v).strip() for k, v in raw.items()}


class OpenAICVService(CVServicePort):
    def __init__(
        self,
        *,
        api_key: Optional[str],
        model: str = "gpt-4o-mini",
        require_llm: bool = False,
    ):
        self.api_key = api_key
        self.model = model
        self.require_llm = require_llm
        self.skill_map = _load_skill_map()

    def extract_cv_profile(
        self,
        *,
        file_bytes: bytes,
        file_name: str,
        role: str,
        level: str,
        manual_text: Optional[str] = None,
    ) -> CVProfile:
        warnings: List[str] = []

        if manual_text and manual_text.strip():
            raw_text = manual_text.strip()
            source_parse_status = "partial"
            warnings.append("Used manual cv_text fallback.")
        else:
            extraction = extract_text_from_file(file_bytes, file_name)
            raw_text = extraction.text
            source_parse_status = extraction.parse_status
            warnings.extend(extraction.warnings)

        if not raw_text:
            return CVProfile(
                parse_status="failed",
                parse_warnings=warnings + ["No extractable CV text found."],
                risk_points=["CV parsing failed. Please upload a text-based PDF/DOCX or paste CV text manually."],
                probe_questions=["Can you briefly walk me through your most relevant experience?"],
                raw_text_preview=None,
            )

        normalized_text = normalize_cv_text(raw_text)
        split_result = split_sections(normalized_text)
        sections = split_result.sections
        warnings.extend(split_result.warnings)

        fallback_data = self._rule_based_extract(
            text=normalized_text,
            role=role,
            level=level,
            sections=sections,
        )

        llm_data, llm_warnings = self._extract_with_openai(
            text=normalized_text,
            role=role,
            level=level,
            sections=sections,
        )
        warnings.extend(llm_warnings)

        merged_data = self._merge_profile_data(fallback_data, llm_data or {})
        merged_data = self._post_process_profile(merged_data, normalized_text, role=role)

        parse_status = "ok"
        if source_parse_status == "failed":
            parse_status = "failed"
        elif source_parse_status == "partial" or warnings:
            parse_status = "partial"

        if self.require_llm and llm_data is None:
            parse_status = "partial"
            warnings.append("OpenAI extraction unavailable; used rule-based fallback.")

        merged_data["parse_status"] = parse_status
        merged_data["parse_warnings"] = warnings
        merged_data["sections"] = sections
        merged_data["raw_text_preview"] = normalized_text[:800]

        try:
            profile = CVProfile.model_validate(merged_data)
        except Exception:
            warnings.append("LLM output validation failed; reverted to rule-based profile.")
            fallback_data = self._post_process_profile(fallback_data, normalized_text, role=role)
            fallback_data["parse_status"] = "partial"
            fallback_data["parse_warnings"] = warnings
            fallback_data["sections"] = sections
            fallback_data["raw_text_preview"] = normalized_text[:800]
            profile = CVProfile.model_validate(fallback_data)

        if not profile.summary:
            profile.summary = profile.candidate_summary
        if not profile.candidate_summary:
            profile.candidate_summary = profile.summary
        return profile

    def _extract_with_openai(
        self,
        *,
        text: str,
        role: str,
        level: str,
        sections: Dict[str, str],
    ) -> Tuple[Optional[Dict[str, Any]], List[str]]:
        warnings: List[str] = []
        if not self.api_key:
            warnings.append("OPENAI_API_KEY not set; skipped OpenAI extraction.")
            return None, warnings

        prompt = self._build_openai_prompt(text=text, role=role, level=level, sections=sections)
        try:
            from openai import OpenAI  # type: ignore

            client = OpenAI(api_key=self.api_key)
            response = client.chat.completions.create(
                model=self.model,
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": "You are a strict CV extraction engine. Return only a valid JSON object.",
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
            )
            response_text = response.choices[0].message.content if response.choices else ""
            payload = self._safe_json_loads(response_text)
            if not isinstance(payload, dict):
                warnings.append("OpenAI response is not a JSON object.")
                return None, warnings
            return payload, warnings
        except Exception as exc:
            warnings.append(f"OpenAI extraction failed: {exc.__class__.__name__}")
            return None, warnings

    def _safe_json_loads(self, raw_text: Optional[str]) -> Any:
        if not raw_text:
            raise ValueError("Empty OpenAI response text")
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            match = re.search(r"\{[\s\S]*\}", cleaned)
            if not match:
                raise
            return json.loads(match.group(0))

    def _build_openai_prompt(
        self,
        *,
        text: str,
        role: str,
        level: str,
        sections: Dict[str, str],
    ) -> str:
        role_family = detect_role_family(role or "")
        role_hint = self._role_prompt_hint(role_family)
        evidence_unit = self._role_evidence_unit(role)
        cv_text = text[:MAX_CV_TEXT_FOR_LLM]
        sections_json = json.dumps(sections, ensure_ascii=False)[:MAX_CV_TEXT_FOR_LLM]
        return f"""
Extract structured information from CV text for interview preparation.

Rules:
- Only extract information explicitly stated in the CV.
- Do not invent company names, metrics, timelines, or technologies.
- If information is missing, use empty values and add concise items to risk_points.
- probe_questions must be grounded in concrete claims from CV.

Target role: {role}
Target level: {level}
Role family: {role_family}
Preferred evidence unit: {evidence_unit}
Role-specific priority:
{role_hint}

Return a JSON object with these keys exactly:
candidate_summary (string),
skills (string[]),
experience_years (number),
experience (array of objects: company,title,start_date,end_date,highlights[]),
projects (array of objects: name,role,tech_stack[],impact,highlights[]),
campaigns (array of objects: name,channels[],budget,kpis[],impact,highlights[]),
hiring_cycles (array of objects: scope,channels[],volume,time_to_fill,offer_acceptance_rate,highlights[]),
situational_cases (array of objects: situation,action,result,highlights[]),
education (array of objects: school,degree,major,graduation_year),
achievements (string[]),
evidence_unit (string: project|experience|campaign_case),
strength_signals (string[]),
risk_points (string[]),
probe_questions (string[]),
summary (string)

Sectioned text:
{sections_json}

Raw CV text:
{cv_text}
""".strip()

    def _role_evidence_unit(self, role: str) -> str:
        role_family = detect_role_family(role or "")
        if role_family == "hr":
            return "experience"
        if role_family == "marketing":
            return "campaign_case"
        return "project"

    def _role_prompt_hint(self, role_family: str) -> str:
        if role_family == "hr":
            return (
                "- Prioritize full-cycle recruitment evidence, sourcing channels, screening/interview handling.\n"
                "- Extract pipeline metrics when present (time-to-fill, offer acceptance, drop-off).\n"
                "- Capture stakeholder conflict or candidate experience situations."
            )
        if role_family == "marketing":
            return (
                "- Prioritize campaign cases with objective, channel mix, budget, KPI and optimization actions.\n"
                "- Capture measurable business impact (ROAS, CTR, CPC, CPA, conversion, CAC).\n"
                "- Extract experimentation/A-B testing evidence and trade-offs."
            )
        return (
            "- Prioritize project ownership, tools/stack, trade-offs, and measurable impact.\n"
            "- Capture practical execution evidence suitable for technical interview probing."
        )

    def _merge_profile_data(self, base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        merged = dict(base)
        for key, value in override.items():
            if value is None:
                continue
            if isinstance(value, str) and not value.strip():
                continue
            if isinstance(value, list) and len(value) == 0:
                continue
            merged[key] = value
        return merged

    def _rule_based_extract(
        self,
        *,
        text: str,
        role: str,
        level: str,
        sections: Dict[str, str],
    ) -> Dict[str, Any]:
        role_family = detect_role_family(role or "")
        evidence_unit = self._role_evidence_unit(role)
        skills = self._extract_skills(text, sections)
        experience = self._extract_experience(sections)
        projects = self._extract_projects(sections)
        campaigns = self._extract_campaigns(text, sections)
        hiring_cycles = self._extract_hiring_cycles(text, sections)
        situational_cases = self._extract_situational_cases(text, sections, role_family=role_family)
        education = self._extract_education(sections)
        achievements = self._extract_achievements(text, sections)

        summary_source = sections.get("summary") or sections.get("experience") or text
        candidate_summary = " ".join(summary_source.split())[:360]
        if len(candidate_summary) < 30:
            candidate_summary = f"Candidate is applying for {role} ({level}) with limited CV detail."

        strength_signals = self._derive_strength_signals(
            text,
            skills,
            projects,
            experience,
            role_family=role_family,
            campaigns=campaigns,
            hiring_cycles=hiring_cycles,
        )
        risk_points = self._derive_risk_points(
            text,
            skills,
            projects,
            experience,
            role_family=role_family,
            campaigns=campaigns,
            hiring_cycles=hiring_cycles,
            level=level,
        )
        probe_questions = self._derive_probe_questions(
            skills,
            projects,
            risk_points,
            role_family=role_family,
            campaigns=campaigns,
            hiring_cycles=hiring_cycles,
            situational_cases=situational_cases,
        )

        experience_years = self._estimate_experience_years(text)
        if experience_years == 0 and level.lower() in {"senior", "lead"}:
            risk_points.append("Seniority level is high but CV does not clearly indicate years of experience.")

        return {
            "skills": skills,
            "experience_years": experience_years,
            "summary": candidate_summary,
            "candidate_summary": candidate_summary,
            "experience": experience,
            "projects": projects,
            "campaigns": campaigns,
            "hiring_cycles": hiring_cycles,
            "situational_cases": situational_cases,
            "education": education,
            "achievements": achievements,
            "evidence_unit": evidence_unit,
            "strength_signals": strength_signals,
            "risk_points": risk_points,
            "probe_questions": probe_questions,
        }

    def _extract_skills(self, text: str, sections: Dict[str, str]) -> List[str]:
        haystack = f"{sections.get('skills', '')}\n{text}".lower()
        found: List[str] = []
        for alias, canonical in self.skill_map.items():
            if re.search(rf"\b{re.escape(alias)}\b", haystack):
                found.append(canonical)
        if not found and sections.get("skills"):
            tokens = re.split(r"[,\n|/]+", sections["skills"])
            for token in tokens:
                value = token.strip()
                if len(value) >= 2:
                    found.append(value)
        return self._dedup_preserve_order(found)[:20]

    def _extract_experience(self, sections: Dict[str, str]) -> List[Dict[str, Any]]:
        text = sections.get("experience", "")
        if not text:
            return []
        blocks = [block.strip() for block in re.split(r"\n\s*\n", text) if block.strip()]
        results: List[Dict[str, Any]] = []
        for block in blocks[:5]:
            lines = [line.strip("- ").strip() for line in block.split("\n") if line.strip()]
            if not lines:
                continue
            header = lines[0]
            date_match = re.search(
                r"((?:19|20)\d{2}(?:[-/](?:0?[1-9]|1[0-2]))?)\s*-\s*(present|current|now|(?:19|20)\d{2}(?:[-/](?:0?[1-9]|1[0-2]))?)",
                header.lower(),
            )
            start_date = date_match.group(1) if date_match else None
            end_date = date_match.group(2) if date_match else None
            item = CVExperienceItem(
                title=header[:120],
                start_date=start_date,
                end_date=end_date,
                highlights=lines[1:5],
            )
            results.append(item.model_dump())
        return results

    def _extract_projects(self, sections: Dict[str, str]) -> List[Dict[str, Any]]:
        text = sections.get("projects", "")
        if not text:
            return []
        blocks = [block.strip() for block in re.split(r"\n\s*\n", text) if block.strip()]
        results: List[Dict[str, Any]] = []
        for block in blocks[:5]:
            lines = [line.strip("- ").strip() for line in block.split("\n") if line.strip()]
            if not lines:
                continue
            title = lines[0][:120]
            joined = " ".join(lines)
            stack = [
                canonical
                for alias, canonical in self.skill_map.items()
                if re.search(rf"\b{re.escape(alias)}\b", joined.lower())
            ]
            item = CVProjectItem(
                name=title,
                tech_stack=self._dedup_preserve_order(stack)[:8],
                impact=lines[1][:180] if len(lines) > 1 else None,
                highlights=lines[1:5],
            )
            results.append(item.model_dump())
        return results

    def _collect_section_text(self, sections: Dict[str, str], names: List[str]) -> str:
        parts: List[str] = []
        for name in names:
            value = sections.get(name, "")
            if value:
                parts.append(value)
        return "\n\n".join(parts).strip()

    def _split_blocks(self, text: str, *, max_blocks: int = 6) -> List[str]:
        if not text:
            return []
        blocks = [block.strip() for block in re.split(r"\n\s*\n", text) if block.strip()]
        if blocks:
            return blocks[:max_blocks]
        lines = [line.strip("- ").strip() for line in text.split("\n") if line.strip()]
        return lines[:max_blocks]

    def _extract_channels(self, text: str, patterns: Dict[str, str]) -> List[str]:
        lowered = text.lower()
        channels: List[str] = []
        for label, pattern in patterns.items():
            if re.search(pattern, lowered):
                channels.append(label)
        return self._dedup_preserve_order(channels)

    def _extract_metric_snippets(self, text: str) -> List[str]:
        patterns = [
            r"\b(?:roas|ctr|cpc|cpa|cpm|cac|conversion rate|time[-\s]?to[-\s]?fill|offer acceptance)\b[^,;\n]*",
            r"\b\d+(?:\.\d+)?\s*%",
            r"\b\d+(?:\.\d+)?\s*x\b",
        ]
        hits: List[str] = []
        lowered = text.lower()
        for pattern in patterns:
            for match in re.finditer(pattern, lowered):
                snippet = match.group(0).strip(" .,:;")
                if snippet:
                    hits.append(snippet)
        return self._dedup_preserve_order(hits)[:8]

    def _extract_campaigns(self, text: str, sections: Dict[str, str]) -> List[Dict[str, Any]]:
        source = self._collect_section_text(
            sections,
            ["campaigns", "projects", "experience", "activities", "awards", "other"],
        )
        keyword_pattern = r"\b(campaign|chien dich|ads?|performance marketing|media buying|seo|content)\b"
        results: List[Dict[str, Any]] = []
        for block in self._split_blocks(source):
            lowered = block.lower()
            if not re.search(keyword_pattern, lowered):
                continue
            lines = [line.strip("- ").strip() for line in block.split("\n") if line.strip()]
            if not lines:
                continue
            channels = self._extract_channels(block, MARKETING_CHANNEL_PATTERNS)
            metrics = self._extract_metric_snippets(block)
            budget_match = re.search(r"\b(budget|ngan sach|spend)\b[^,;\n]*", lowered)
            campaign = CVCampaignItem(
                name=lines[0][:120],
                channels=channels[:6],
                budget=budget_match.group(0).strip() if budget_match else None,
                kpis=metrics[:6],
                impact=lines[1][:180] if len(lines) > 1 else None,
                highlights=lines[1:5],
            )
            results.append(campaign.model_dump())
            if len(results) >= 6:
                break
        return results

    def _extract_hiring_cycles(self, text: str, sections: Dict[str, str]) -> List[Dict[str, Any]]:
        source = self._collect_section_text(
            sections,
            ["recruitment", "experience", "activities", "projects", "other"],
        )
        keyword_pattern = r"\b(recruit|tuyen dung|talent acquisition|sourcing|screening|interview|offer)\b"
        results: List[Dict[str, Any]] = []
        for block in self._split_blocks(source):
            lowered = block.lower()
            if not re.search(keyword_pattern, lowered):
                continue
            lines = [line.strip("- ").strip() for line in block.split("\n") if line.strip()]
            if not lines:
                continue
            channels = self._extract_channels(block, HR_CHANNEL_PATTERNS)
            volume_match = re.search(r"\b\d+\s*(candidate|ung vien|position|vi tri|role)s?\b", lowered)
            ttf_match = re.search(r"\b(time[-\s]?to[-\s]?fill|ttf)\b[^,;\n]*", lowered)
            offer_match = re.search(r"\b(offer acceptance|acceptance rate)\b[^,;\n]*", lowered)
            cycle = CVHiringCycleItem(
                scope=lines[0][:120],
                channels=channels[:6],
                volume=volume_match.group(0).strip() if volume_match else None,
                time_to_fill=ttf_match.group(0).strip() if ttf_match else None,
                offer_acceptance_rate=offer_match.group(0).strip() if offer_match else None,
                highlights=lines[1:5],
            )
            results.append(cycle.model_dump())
            if len(results) >= 6:
                break
        return results

    def _extract_situational_cases(
        self,
        text: str,
        sections: Dict[str, str],
        *,
        role_family: str,
    ) -> List[Dict[str, Any]]:
        source = self._collect_section_text(sections, ["experience", "activities", "projects", "other"])
        if role_family == "hr":
            keyword_pattern = r"\b(conflict|xung dot|pushback|stakeholder|candidate experience)\b"
        elif role_family == "marketing":
            keyword_pattern = r"\b(drop|giam|underperform|optimi[sz]e|trade[-\s]?off|budget)\b"
        else:
            keyword_pattern = r"\b(trade[-\s]?off|issue|problem|challenge)\b"

        results: List[Dict[str, Any]] = []
        for block in self._split_blocks(source):
            lowered = block.lower()
            if not re.search(keyword_pattern, lowered):
                continue
            lines = [line.strip("- ").strip() for line in block.split("\n") if line.strip()]
            if not lines:
                continue
            case = CVSituationalCaseItem(
                situation=lines[0][:180],
                action=lines[1][:220] if len(lines) > 1 else None,
                result=lines[2][:220] if len(lines) > 2 else None,
                highlights=lines[:4],
            )
            results.append(case.model_dump())
            if len(results) >= 5:
                break
        return results

    def _extract_achievements(self, text: str, sections: Dict[str, str]) -> List[str]:
        source = self._collect_section_text(sections, ["awards", "activities", "experience", "campaigns", "other"])
        lines = [line.strip("- ").strip() for line in source.split("\n") if line.strip()]
        candidates: List[str] = []
        for line in lines:
            lowered = line.lower()
            if re.search(r"\b(award|achievement|giai|thanh tich|kpi|roas|ctr|time[-\s]?to[-\s]?fill)\b", lowered):
                candidates.append(line[:180])
        return self._dedup_preserve_order(candidates)[:12]

    def _extract_education(self, sections: Dict[str, str]) -> List[Dict[str, Any]]:
        text = sections.get("education", "")
        if not text:
            return []
        lines = [line.strip("- ").strip() for line in text.split("\n") if line.strip()]
        results: List[Dict[str, Any]] = []
        for line in lines[:4]:
            year_match = re.search(r"(19|20)\d{2}", line)
            item = CVEducationItem(
                school=line[:120],
                graduation_year=year_match.group(0) if year_match else None,
            )
            results.append(item.model_dump())
        return results

    def _derive_strength_signals(
        self,
        text: str,
        skills: List[str],
        projects: List[Dict[str, Any]],
        experience: List[Dict[str, Any]],
        *,
        role_family: str,
        campaigns: List[Dict[str, Any]],
        hiring_cycles: List[Dict[str, Any]],
    ) -> List[str]:
        signals: List[str] = []
        if len(skills) >= 4:
            signals.append("Skill set breadth is relevant to target role.")
        if role_family == "marketing":
            if campaigns:
                signals.append("CV contains campaign evidence with channel and KPI context.")
        elif role_family == "hr":
            if hiring_cycles:
                signals.append("CV contains recruitment lifecycle evidence that can be probed in depth.")
        elif projects:
            signals.append("CV contains project evidence that can be probed in depth.")
        if re.search(r"\b\d+%|\b\d+\s*(x|times?)\b", text.lower()):
            signals.append("CV includes measurable impact metrics.")
        if experience:
            signals.append("Work experience section is present.")
        return self._dedup_preserve_order(signals)[:6]

    def _derive_risk_points(
        self,
        text: str,
        skills: List[str],
        projects: List[Dict[str, Any]],
        experience: List[Dict[str, Any]],
        *,
        role_family: str,
        campaigns: List[Dict[str, Any]],
        hiring_cycles: List[Dict[str, Any]],
        level: str,
    ) -> List[str]:
        risks: List[str] = []
        if len(skills) < 3:
            risks.append("Skill evidence is limited for interview calibration.")
        if role_family == "marketing":
            if not campaigns:
                risks.append("No concrete campaign case (objective-channel-KPI) detected.")
        elif role_family == "hr":
            if not hiring_cycles and not experience:
                risks.append("No clear full-cycle recruitment evidence detected.")
        elif not projects:
            risks.append("No explicit project section detected.")
        if not re.search(r"\b\d+%|\b\d+\s*(x|times?)\b", text.lower()):
            risks.append("Few measurable outcomes are stated in CV claims.")
        if not experience and not (
            (role_family == "hr" and hiring_cycles)
            or (role_family == "marketing" and campaigns)
        ):
            level_key = (level or "").strip().lower()
            if level_key in {"junior", "intern", "fresher", "entry", "entry-level"}:
                risks.append(
                    "No formal professional work experience listed; evaluate through internship, activity, or case evidence."
                )
            else:
                risks.append("Work experience details are sparse or missing.")
        return self._dedup_preserve_order(risks)[:6]

    def _derive_probe_questions(
        self,
        skills: List[str],
        projects: List[Dict[str, Any]],
        risk_points: List[str],
        *,
        role_family: str,
        campaigns: List[Dict[str, Any]],
        hiring_cycles: List[Dict[str, Any]],
        situational_cases: List[Dict[str, Any]],
    ) -> List[str]:
        questions: List[str] = []
        if role_family == "marketing":
            if campaigns:
                campaign_name = campaigns[0].get("name") or "one campaign"
                questions.append(
                    f"For {campaign_name}, what objective, channel mix, and KPI target did you set?"
                )
                questions.append(
                    "When campaign performance dropped, what optimization steps did you take and why?"
                )
            else:
                questions.append(
                    "Describe one campaign you operated end-to-end, including KPI baseline and final outcome."
                )
            if any("measurable outcomes" in risk.lower() for risk in risk_points):
                questions.append(
                    "Can you quantify CTR/ROAS/CAC impact and explain how you tracked those numbers?"
                )
            return self._dedup_preserve_order(questions)[:8]

        if role_family == "hr":
            if hiring_cycles:
                questions.append(
                    "Walk me through one full-cycle hiring case from JD intake to offer closure."
                )
            else:
                questions.append(
                    "Describe one recruitment case where you handled sourcing, screening, and stakeholder alignment."
                )
            if situational_cases:
                questions.append(
                    "Tell me about a conflict with a hiring manager or candidate and how you resolved it."
                )
            else:
                questions.append(
                    "How do you handle pushback when hiring manager expectations and candidate reality do not match?"
                )
            if any("measurable outcomes" in risk.lower() for risk in risk_points):
                questions.append(
                    "Which hiring metrics did you track (time-to-fill, offer acceptance), and what improvement did you achieve?"
                )
            return self._dedup_preserve_order(questions)[:8]

        for skill in skills[:4]:
            questions.append(
                f"You mentioned {skill}. Can you describe a concrete task where you used it and its impact?"
            )
        if projects:
            project_name = projects[0].get("name") or "your project"
            questions.append(
                f"In {project_name}, what was the toughest trade-off and how did you resolve it?"
            )
        for risk in risk_points[:2]:
            if "measurable outcomes" in risk.lower():
                questions.append(
                    "Can you quantify the result of one key project and explain how you measured it?"
                )
            elif "skill evidence" in risk.lower():
                questions.append(
                    "Which of your listed skills are production-proven, and where exactly did you apply them?"
                )
        if not questions:
            questions.append(
                "Walk me through one representative project from problem definition to final outcome."
            )
        return self._dedup_preserve_order(questions)[:8]

    def _estimate_experience_years(self, text: str) -> int:
        explicit_match = re.search(r"\b(\d{1,2})\+?\s*(years|year|yrs|nam)\b", text.lower())
        if explicit_match:
            return max(0, min(40, int(explicit_match.group(1))))

        years = [int(m.group(0)) for m in re.finditer(r"\b(19|20)\d{2}\b", text)]
        if len(years) >= 2:
            span = max(years) - min(years)
            current_year = datetime.utcnow().year
            if max(years) <= current_year + 1:
                return max(0, min(40, span))
        return 0

    def _post_process_profile(self, data: Dict[str, Any], text: str, *, role: str) -> Dict[str, Any]:
        skills = data.get("skills") or []
        normalized_skills = []
        for skill in skills:
            value = str(skill).strip()
            if not value:
                continue
            canonical = self.skill_map.get(value.lower(), value)
            normalized_skills.append(canonical)
        data["skills"] = self._dedup_preserve_order(normalized_skills)[:20]
        data["campaigns"] = self._normalize_campaign_items(data.get("campaigns"))
        data["hiring_cycles"] = self._normalize_hiring_cycle_items(data.get("hiring_cycles"))
        data["situational_cases"] = self._normalize_situational_case_items(data.get("situational_cases"))

        achievements = [str(item).strip() for item in (data.get("achievements") or []) if str(item).strip()]
        data["achievements"] = self._dedup_preserve_order(achievements)[:12]

        evidence_unit = str(data.get("evidence_unit") or "").strip().lower()
        if evidence_unit not in {"project", "experience", "campaign_case"}:
            evidence_unit = self._role_evidence_unit(role)
        data["evidence_unit"] = evidence_unit

        if not data.get("candidate_summary"):
            data["candidate_summary"] = data.get("summary", "")
        if not data.get("summary"):
            data["summary"] = data.get("candidate_summary", "")

        if not data.get("experience_years"):
            data["experience_years"] = self._estimate_experience_years(text)

        return data

    def _normalize_campaign_items(self, value: Any) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for item in self._as_list(value):
            if isinstance(item, str) and item.strip():
                results.append(CVCampaignItem(name=item.strip()).model_dump())
                continue
            if not isinstance(item, dict):
                continue
            channels = self._dedup_preserve_order(
                [str(channel).strip() for channel in self._as_list(item.get("channels")) if str(channel).strip()]
            )[:6]
            kpis = self._dedup_preserve_order(
                [str(kpi).strip() for kpi in self._as_list(item.get("kpis") or item.get("metrics")) if str(kpi).strip()]
            )[:6]
            results.append(
                CVCampaignItem(
                    name=str(item.get("name") or item.get("title") or "").strip() or None,
                    channels=channels,
                    budget=str(item.get("budget") or item.get("spend") or "").strip() or None,
                    kpis=kpis,
                    impact=str(item.get("impact") or item.get("result") or "").strip() or None,
                    highlights=self._dedup_preserve_order(
                        [str(h).strip() for h in self._as_list(item.get("highlights")) if str(h).strip()]
                    )[:6],
                ).model_dump()
            )
        return results[:8]

    def _normalize_hiring_cycle_items(self, value: Any) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for item in self._as_list(value):
            if isinstance(item, str) and item.strip():
                results.append(CVHiringCycleItem(scope=item.strip()).model_dump())
                continue
            if not isinstance(item, dict):
                continue
            channels = self._dedup_preserve_order(
                [str(channel).strip() for channel in self._as_list(item.get("channels")) if str(channel).strip()]
            )[:6]
            results.append(
                CVHiringCycleItem(
                    scope=str(item.get("scope") or item.get("name") or "").strip() or None,
                    channels=channels,
                    volume=str(item.get("volume") or item.get("hiring_volume") or "").strip() or None,
                    time_to_fill=str(item.get("time_to_fill") or item.get("ttf") or "").strip() or None,
                    offer_acceptance_rate=str(item.get("offer_acceptance_rate") or item.get("acceptance_rate") or "").strip() or None,
                    highlights=self._dedup_preserve_order(
                        [str(h).strip() for h in self._as_list(item.get("highlights")) if str(h).strip()]
                    )[:6],
                ).model_dump()
            )
        return results[:8]

    def _normalize_situational_case_items(self, value: Any) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for item in self._as_list(value):
            if isinstance(item, str) and item.strip():
                results.append(CVSituationalCaseItem(situation=item.strip()).model_dump())
                continue
            if not isinstance(item, dict):
                continue
            results.append(
                CVSituationalCaseItem(
                    situation=str(item.get("situation") or item.get("context") or "").strip() or None,
                    action=str(item.get("action") or "").strip() or None,
                    result=str(item.get("result") or item.get("impact") or "").strip() or None,
                    highlights=self._dedup_preserve_order(
                        [str(h).strip() for h in self._as_list(item.get("highlights")) if str(h).strip()]
                    )[:6],
                ).model_dump()
            )
        return results[:8]

    def _as_list(self, value: Any) -> List[Any]:
        if value is None:
            return []
        if isinstance(value, list):
            return value
        if isinstance(value, tuple):
            return list(value)
        return [value]

    def _dedup_preserve_order(self, values: List[str]) -> List[str]:
        seen = set()
        result = []
        for value in values:
            key = value.strip().lower()
            if not key or key in seen:
                continue
            seen.add(key)
            result.append(value.strip())
        return result
