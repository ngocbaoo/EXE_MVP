import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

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
DEFAULT_GEMINI_MODELS = ["gemini-2.5-flash", "gemini-2.5-flash-lite"]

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


class GeminiCVService(CVServicePort):
    def __init__(
        self,
        *,
        api_keys: Optional[Sequence[str]] = None,
        models: Optional[Sequence[str]] = None,
        require_llm: bool = False,
    ):
        self.api_keys = [key.strip() for key in (api_keys or []) if key and key.strip()]
        parsed_models = [model.strip() for model in (models or []) if model and model.strip()]
        self.models = parsed_models or list(DEFAULT_GEMINI_MODELS)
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
        reference_date = datetime.utcnow().date()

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

        llm_data, llm_warnings = self._extract_with_gemini(
            text=normalized_text,
            role=role,
            level=level,
            sections=sections,
            reference_date=reference_date.isoformat(),
        )
        warnings.extend(llm_warnings)
        if llm_data is not None:
            llm_data, shape_warnings = self._normalize_llm_profile_data(llm_data)
            warnings.extend(shape_warnings)

        merged_data = self._merge_profile_data(fallback_data, llm_data or {})
        merged_data = self._post_process_profile(merged_data, normalized_text, level=level, role=role)
        merged_data = self._normalize_profile_text_items(merged_data, level=level)
        merged_data = self._enforce_temporal_consistency(
            merged_data,
            reference_year=reference_date.year,
        )

        parse_status = "ok"
        if source_parse_status == "failed":
            parse_status = "failed"
        elif source_parse_status == "partial" or warnings:
            parse_status = "partial"

        if self.require_llm and llm_data is None:
            parse_status = "partial"
            warnings.append("Gemini extraction unavailable; used rule-based fallback.")

        merged_data["parse_status"] = parse_status
        merged_data["parse_warnings"] = warnings
        merged_data["sections"] = sections
        merged_data["raw_text_preview"] = normalized_text[:800]

        try:
            profile = CVProfile.model_validate(merged_data)
        except Exception as exc:
            warnings.append(
                f"LLM output validation failed ({exc.__class__.__name__}); reverted to rule-based profile."
            )
            fallback_data = self._post_process_profile(fallback_data, normalized_text, level=level, role=role)
            fallback_data = self._normalize_profile_text_items(fallback_data, level=level)
            fallback_data = self._enforce_temporal_consistency(
                fallback_data,
                reference_year=reference_date.year,
            )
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

    def _extract_with_gemini(
        self,
        *,
        text: str,
        role: str,
        level: str,
        sections: Dict[str, str],
        reference_date: str,
    ) -> Tuple[Optional[Dict[str, Any]], List[str]]:
        warnings: List[str] = []
        if not self.api_keys:
            warnings.append("GEMINI_API_KEYS not set; skipped Gemini extraction.")
            return None, warnings

        prompt = self._build_gemini_prompt(
            text=text,
            role=role,
            level=level,
            sections=sections,
            reference_date=reference_date,
        )

        try:
            from google import genai  # type: ignore
        except Exception:
            warnings.append("google-genai is not installed; skipped Gemini extraction.")
            return None, warnings

        primary_model = self.models[0] if self.models else "unknown"
        failover_used = False

        for key_index, api_key in enumerate(self.api_keys, start=1):
            try:
                client = genai.Client(api_key=api_key)
            except Exception as exc:
                warnings.append(
                    f"Gemini key #{key_index} client init failed ({exc.__class__.__name__}); trying next key."
                )
                failover_used = True
                continue

            for model_index, model in enumerate(self.models):
                try:
                    response = client.models.generate_content(
                        model=model,
                        contents=prompt,
                        config={"response_mime_type": "application/json"},
                    )
                    response_text = self._extract_response_text(response)
                    payload = self._safe_json_loads(response_text)
                    if not isinstance(payload, dict):
                        warnings.append(
                            f"Gemini response is not a JSON object on model '{model}' (key #{key_index})."
                        )
                        failover_used = True
                        continue

                    if key_index > 1 or model_index > 0 or failover_used:
                        warnings.append(
                            f"Gemini extraction succeeded via failover (key #{key_index}, model '{model}')."
                        )
                    return payload, warnings
                except Exception as exc:
                    error_text = self._error_text(exc)

                    if self._is_auth_error(error_text):
                        warnings.append(
                            f"Gemini key #{key_index} rejected ({exc.__class__.__name__}); switching to next key."
                        )
                        failover_used = True
                        break

                    if self._is_quota_or_rate_limit_error(error_text):
                        if model_index + 1 < len(self.models):
                            warnings.append(
                                f"Gemini model '{model}' hit quota/rate limit on key #{key_index}; trying next model."
                            )
                        else:
                            warnings.append(
                                f"Gemini key #{key_index} exhausted across all configured models; switching to next key."
                            )
                        failover_used = True
                        continue

                    if self._is_model_unavailable_error(error_text):
                        warnings.append(
                            f"Gemini model '{model}' unavailable on key #{key_index}; trying next model/key."
                        )
                        failover_used = True
                        continue

                    warnings.append(
                        f"Gemini extraction failed on model '{model}' key #{key_index}: {exc.__class__.__name__}."
                    )
                    failover_used = True
                    continue

        warnings.append(
            f"Gemini extraction failed after exhausting {len(self.api_keys)} key(s) and {len(self.models)} model(s)."
        )
        warnings.append(f"Primary model '{primary_model}' could not complete extraction.")
        return None, warnings

    def _normalize_llm_profile_data(
        self,
        payload: Dict[str, Any],
    ) -> Tuple[Dict[str, Any], List[str]]:
        warnings: List[str] = []
        normalized: Dict[str, Any] = {}

        if not isinstance(payload, dict):
            warnings.append("Gemini payload is not a JSON object; ignored.")
            return normalized, warnings

        raw_candidate_summary = payload.get("candidate_summary") or payload.get("summary")
        candidate_summary = self._to_text(raw_candidate_summary, max_len=600) or ""
        if not candidate_summary:
            candidate_summary_parts = self._to_string_list(
                raw_candidate_summary,
                limit=3,
                split_on_commas=False,
            )
            candidate_summary = " ".join(candidate_summary_parts).strip()
        summary = self._to_text(payload.get("summary"), max_len=600) or candidate_summary

        normalized["candidate_summary"] = candidate_summary
        normalized["summary"] = summary
        normalized["skills"] = self._to_string_list(
            payload.get("skills"),
            limit=25,
            split_on_commas=True,
        )
        normalized["experience_years"] = self._to_int_years(payload.get("experience_years"))
        normalized["experience"] = self._normalize_experience(payload)
        normalized["projects"] = self._normalize_projects(payload)
        normalized["campaigns"] = self._normalize_campaigns(payload)
        normalized["hiring_cycles"] = self._normalize_hiring_cycles(payload)
        normalized["situational_cases"] = self._normalize_situational_cases(payload)
        normalized["education"] = self._normalize_education(payload)
        normalized["achievements"] = self._to_string_list(
            payload.get("achievements") or payload.get("key_achievements"),
            limit=12,
            split_on_commas=False,
        )
        normalized["evidence_unit"] = self._to_text(payload.get("evidence_unit"), max_len=40)
        normalized["strength_signals"] = self._to_string_list(
            payload.get("strength_signals"),
            limit=10,
            split_on_commas=False,
        )
        normalized["risk_points"] = self._to_string_list(
            payload.get("risk_points"),
            limit=10,
            split_on_commas=False,
        )
        normalized["probe_questions"] = self._to_string_list(
            payload.get("probe_questions"),
            limit=10,
            split_on_commas=False,
        )

        if not any(
            [
                normalized["skills"],
                normalized["experience"],
                normalized["projects"],
                normalized["campaigns"],
                normalized["hiring_cycles"],
                normalized["situational_cases"],
                normalized["education"],
                normalized["achievements"],
                normalized["strength_signals"],
                normalized["risk_points"],
                normalized["probe_questions"],
                normalized["candidate_summary"],
            ]
        ):
            warnings.append("Gemini payload had no usable structured fields; fallback data retained.")

        return normalized, warnings

    def _normalize_experience(self, payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        raw = payload.get("experience")
        if raw is None:
            raw = payload.get("work_experience")

        results: List[Dict[str, Any]] = []
        for item in self._as_list(raw):
            if isinstance(item, str):
                title = self._to_text(item, max_len=120)
                if title:
                    results.append(
                        CVExperienceItem(title=title, highlights=[]).model_dump()
                    )
                continue
            if not isinstance(item, dict):
                continue

            normalized_item = CVExperienceItem(
                company=self._to_text(item.get("company") or item.get("organization"), max_len=120),
                title=self._to_text(item.get("title") or item.get("position") or item.get("role"), max_len=120),
                start_date=self._to_text(item.get("start_date") or item.get("start") or item.get("from"), max_len=40),
                end_date=self._to_text(item.get("end_date") or item.get("end") or item.get("to"), max_len=40),
                highlights=self._to_string_list(
                    item.get("highlights")
                    or item.get("description")
                    or item.get("responsibilities"),
                    limit=8,
                    split_on_commas=False,
                ),
            )
            if any(
                [
                    normalized_item.company,
                    normalized_item.title,
                    normalized_item.start_date,
                    normalized_item.end_date,
                    normalized_item.highlights,
                ]
            ):
                results.append(normalized_item.model_dump())

        return results[:8]

    def _normalize_projects(self, payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        raw = payload.get("projects")
        if raw is None:
            raw = payload.get("project_experience")

        results: List[Dict[str, Any]] = []
        for item in self._as_list(raw):
            if isinstance(item, str):
                name = self._to_text(item, max_len=120)
                if name:
                    results.append(CVProjectItem(name=name, tech_stack=[], highlights=[]).model_dump())
                continue
            if not isinstance(item, dict):
                continue

            normalized_item = CVProjectItem(
                name=self._to_text(item.get("name") or item.get("title") or item.get("project"), max_len=120),
                role=self._to_text(item.get("role") or item.get("position"), max_len=120),
                tech_stack=self._to_string_list(
                    item.get("tech_stack")
                    or item.get("stack")
                    or item.get("technologies")
                    or item.get("tools"),
                    limit=12,
                    split_on_commas=True,
                ),
                impact=self._to_text(item.get("impact") or item.get("outcome") or item.get("result"), max_len=220),
                highlights=self._to_string_list(
                    item.get("highlights")
                    or item.get("description")
                    or item.get("responsibilities"),
                    limit=8,
                    split_on_commas=False,
                ),
            )
            if any(
                [
                    normalized_item.name,
                    normalized_item.role,
                    normalized_item.tech_stack,
                    normalized_item.impact,
                    normalized_item.highlights,
                ]
            ):
                results.append(normalized_item.model_dump())

        return results[:8]

    def _normalize_campaigns(self, payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        raw = payload.get("campaigns")
        if raw is None:
            raw = payload.get("marketing_campaigns")

        results: List[Dict[str, Any]] = []
        for item in self._as_list(raw):
            if isinstance(item, str):
                name = self._to_text(item, max_len=120)
                if name:
                    results.append(CVCampaignItem(name=name).model_dump())
                continue
            if not isinstance(item, dict):
                continue

            normalized_item = CVCampaignItem(
                name=self._to_text(item.get("name") or item.get("title") or item.get("campaign"), max_len=120),
                channels=self._to_string_list(
                    item.get("channels") or item.get("channel_mix") or item.get("platforms"),
                    limit=8,
                    split_on_commas=True,
                ),
                budget=self._to_text(item.get("budget") or item.get("spend"), max_len=120),
                kpis=self._to_string_list(
                    item.get("kpis") or item.get("metrics"),
                    limit=8,
                    split_on_commas=True,
                ),
                impact=self._to_text(item.get("impact") or item.get("result") or item.get("outcome"), max_len=220),
                highlights=self._to_string_list(
                    item.get("highlights")
                    or item.get("description")
                    or item.get("actions"),
                    limit=8,
                    split_on_commas=False,
                ),
            )
            if any(
                [
                    normalized_item.name,
                    normalized_item.channels,
                    normalized_item.budget,
                    normalized_item.kpis,
                    normalized_item.impact,
                    normalized_item.highlights,
                ]
            ):
                results.append(normalized_item.model_dump())

        return results[:8]

    def _normalize_hiring_cycles(self, payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        raw = payload.get("hiring_cycles")
        if raw is None:
            raw = payload.get("recruitment_cycles")

        results: List[Dict[str, Any]] = []
        for item in self._as_list(raw):
            if isinstance(item, str):
                scope = self._to_text(item, max_len=120)
                if scope:
                    results.append(CVHiringCycleItem(scope=scope).model_dump())
                continue
            if not isinstance(item, dict):
                continue

            normalized_item = CVHiringCycleItem(
                scope=self._to_text(item.get("scope") or item.get("name") or item.get("title"), max_len=120),
                channels=self._to_string_list(
                    item.get("channels") or item.get("sources"),
                    limit=8,
                    split_on_commas=True,
                ),
                volume=self._to_text(item.get("volume") or item.get("hiring_volume"), max_len=120),
                time_to_fill=self._to_text(item.get("time_to_fill") or item.get("ttf"), max_len=120),
                offer_acceptance_rate=self._to_text(
                    item.get("offer_acceptance_rate") or item.get("acceptance_rate"),
                    max_len=120,
                ),
                highlights=self._to_string_list(
                    item.get("highlights")
                    or item.get("description")
                    or item.get("actions"),
                    limit=8,
                    split_on_commas=False,
                ),
            )
            if any(
                [
                    normalized_item.scope,
                    normalized_item.channels,
                    normalized_item.volume,
                    normalized_item.time_to_fill,
                    normalized_item.offer_acceptance_rate,
                    normalized_item.highlights,
                ]
            ):
                results.append(normalized_item.model_dump())

        return results[:8]

    def _normalize_situational_cases(self, payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        raw = payload.get("situational_cases")
        if raw is None:
            raw = payload.get("stakeholder_cases")

        results: List[Dict[str, Any]] = []
        for item in self._as_list(raw):
            if isinstance(item, str):
                situation = self._to_text(item, max_len=220)
                if situation:
                    results.append(CVSituationalCaseItem(situation=situation).model_dump())
                continue
            if not isinstance(item, dict):
                continue

            normalized_item = CVSituationalCaseItem(
                situation=self._to_text(item.get("situation") or item.get("context"), max_len=220),
                action=self._to_text(item.get("action"), max_len=220),
                result=self._to_text(item.get("result") or item.get("impact"), max_len=220),
                highlights=self._to_string_list(
                    item.get("highlights")
                    or item.get("description"),
                    limit=8,
                    split_on_commas=False,
                ),
            )
            if any(
                [
                    normalized_item.situation,
                    normalized_item.action,
                    normalized_item.result,
                    normalized_item.highlights,
                ]
            ):
                results.append(normalized_item.model_dump())

        return results[:8]

    def _normalize_education(self, payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        raw = payload.get("education")
        if raw is None:
            raw = payload.get("academics")

        results: List[Dict[str, Any]] = []
        for item in self._as_list(raw):
            if isinstance(item, str):
                school = self._to_text(item, max_len=120)
                if school:
                    results.append(CVEducationItem(school=school).model_dump())
                continue
            if not isinstance(item, dict):
                continue

            normalized_item = CVEducationItem(
                school=self._to_text(item.get("school") or item.get("university") or item.get("institution"), max_len=120),
                degree=self._to_text(item.get("degree") or item.get("qualification"), max_len=120),
                major=self._to_text(item.get("major") or item.get("field"), max_len=120),
                graduation_year=self._to_text(
                    item.get("graduation_year") or item.get("year") or item.get("end_year"),
                    max_len=40,
                ),
            )
            if any(
                [
                    normalized_item.school,
                    normalized_item.degree,
                    normalized_item.major,
                    normalized_item.graduation_year,
                ]
            ):
                results.append(normalized_item.model_dump())

        return results[:6]

    def _to_int_years(self, value: Any) -> int:
        if isinstance(value, bool):
            return 0
        if isinstance(value, (int, float)):
            return max(0, min(40, int(value)))
        if isinstance(value, str):
            matched = re.search(r"\d{1,2}", value)
            if matched:
                return max(0, min(40, int(matched.group(0))))
        return 0

    def _to_text(self, value: Any, *, max_len: int = 400) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, str):
            text = value.strip()
        elif isinstance(value, (int, float)):
            text = str(value).strip()
        else:
            return None
        if not text:
            return None
        text = re.sub(r"\s+", " ", text).strip()
        return text[:max_len]

    def _to_string_list(
        self,
        value: Any,
        *,
        limit: int = 20,
        split_on_commas: bool = False,
    ) -> List[str]:
        values: List[str] = []

        def _append(item: Any) -> None:
            if item is None:
                return
            if isinstance(item, str):
                separator_pattern = r"[\n;|]+" if not split_on_commas else r"[\n,;|]+"
                fragments = re.split(separator_pattern, item)
                for fragment in fragments:
                    text = fragment.strip()
                    if text:
                        values.append(text)
                return
            if isinstance(item, (int, float)):
                values.append(str(item))
                return
            if isinstance(item, dict):
                for key in ("name", "value", "skill", "text", "title", "question"):
                    text = self._to_text(item.get(key), max_len=220)
                    if text:
                        values.append(text)
                        return
                return
            if isinstance(item, (list, tuple, set)):
                for sub_item in item:
                    _append(sub_item)

        _append(value)
        return self._dedup_preserve_order(values)[:limit]

    def _as_list(self, value: Any) -> List[Any]:
        if value is None:
            return []
        if isinstance(value, list):
            return value
        if isinstance(value, tuple):
            return list(value)
        return [value]

    def _normalize_profile_text_items(self, data: Dict[str, Any], *, level: str) -> Dict[str, Any]:
        normalized = dict(data)
        normalized["summary"] = self._normalize_text_block(normalized.get("summary", ""))
        normalized["candidate_summary"] = self._normalize_text_block(
            normalized.get("candidate_summary", "")
        )

        risk_points = self._normalize_sentence_list(
            normalized.get("risk_points", []),
            is_question=False,
        )
        probe_questions = self._normalize_sentence_list(
            normalized.get("probe_questions", []),
            is_question=True,
        )
        strength_signals = self._normalize_sentence_list(
            normalized.get("strength_signals", []),
            is_question=False,
        )
        achievements = self._normalize_sentence_list(
            normalized.get("achievements", []),
            is_question=False,
        )

        level_key = (level or "").strip().lower()
        if level_key in {"junior", "intern", "fresher", "entry", "entry-level"}:
            softened_risks: List[str] = []
            for risk in risk_points:
                lowered = risk.lower()
                if "no formal professional work experience" in lowered:
                    softened_risks.append(
                        "No formal professional work experience listed; prioritize project depth and learning agility."
                    )
                    continue
                softened_risks.append(risk)
            risk_points = softened_risks

        normalized["risk_points"] = self._dedup_preserve_order(risk_points)[:10]
        normalized["probe_questions"] = self._dedup_preserve_order(probe_questions)[:10]
        normalized["strength_signals"] = self._dedup_preserve_order(strength_signals)[:10]
        normalized["achievements"] = self._dedup_preserve_order(achievements)[:12]
        return normalized

    def _normalize_text_block(self, value: Any, *, max_len: int = 600) -> str:
        text = self._to_text(value, max_len=max_len) or ""
        text = re.sub(r"\s+", " ", text).strip()
        text = re.sub(r"\s+([,.!?;:])", r"\1", text)
        return text

    def _normalize_sentence_list(self, values: Any, *, is_question: bool) -> List[str]:
        normalized_items: List[str] = []
        for raw in self._as_list(values):
            text = self._to_text(raw, max_len=360)
            if not text:
                continue
            text = re.sub(r"\s+", " ", text).strip()
            text = re.sub(r"\s+([,.!?;:])", r"\1", text)
            text = text.strip(" ,;")
            if not text:
                continue
            if text[0].islower():
                text = text[0].upper() + text[1:]
            if is_question:
                if not text.endswith("?"):
                    text = text.rstrip(".!") + "?"
            else:
                if not re.search(r"[.!?]$", text):
                    text = text + "."
            normalized_items.append(text)
        return normalized_items

    def _enforce_temporal_consistency(
        self,
        data: Dict[str, Any],
        *,
        reference_year: int,
    ) -> Dict[str, Any]:
        normalized = dict(data)
        risk_points: List[str] = []
        for risk in self._as_list(normalized.get("risk_points", [])):
            text = self._to_text(risk, max_len=360)
            if not text:
                continue
            years = self._extract_years(text)
            lowered = text.lower()
            has_future_claim = any(
                keyword in lowered for keyword in ("future", "planned", "projected")
            )
            if years and has_future_claim and max(years) <= reference_year:
                risk_points.append(self._rewrite_future_claim(years, reference_year, is_question=False))
            else:
                risk_points.append(text)

        probe_questions: List[str] = []
        for question in self._as_list(normalized.get("probe_questions", [])):
            text = self._to_text(question, max_len=360)
            if not text:
                continue
            years = self._extract_years(text)
            lowered = text.lower()
            if years and "future" in lowered and max(years) <= reference_year:
                probe_questions.append(self._rewrite_future_claim(years, reference_year, is_question=True))
            else:
                probe_questions.append(text)

        normalized["risk_points"] = self._normalize_sentence_list(
            self._dedup_preserve_order(risk_points)[:10],
            is_question=False,
        )
        normalized["probe_questions"] = self._normalize_sentence_list(
            self._dedup_preserve_order(probe_questions)[:10],
            is_question=True,
        )
        return normalized

    def _extract_years(self, text: str) -> List[int]:
        return [int(match.group(0)) for match in re.finditer(r"\b(?:19|20)\d{2}\b", text)]

    def _rewrite_future_claim(self, years: List[int], reference_year: int, *, is_question: bool) -> str:
        if not years:
            base = f"Clarify whether activities are completed or ongoing as of {reference_year}"
            return base + ("?" if is_question else ".")

        unique_years = sorted(set(years))
        if len(unique_years) == 1:
            years_text = str(unique_years[0])
        else:
            years_text = f"{unique_years[0]}-{unique_years[-1]}"

        if is_question:
            return (
                f"Given activities dated {years_text}, which are completed and which are ongoing as of {reference_year}?"
            )
        return (
            f"Activities dated {years_text} should be clarified as completed versus ongoing as of {reference_year}."
        )

    def _extract_response_text(self, response: Any) -> str:
        if hasattr(response, "text") and isinstance(response.text, str) and response.text.strip():
            return response.text

        candidates = getattr(response, "candidates", None)
        if candidates:
            for candidate in candidates:
                content = getattr(candidate, "content", None)
                parts = getattr(content, "parts", None)
                if not parts:
                    continue
                for part in parts:
                    part_text = getattr(part, "text", None)
                    if isinstance(part_text, str) and part_text.strip():
                        return part_text

        raise ValueError("Empty Gemini response text")

    def _safe_json_loads(self, raw_text: str) -> Any:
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

    def _error_text(self, exc: Exception) -> str:
        return f"{exc.__class__.__name__}: {exc}".lower()

    def _is_quota_or_rate_limit_error(self, error_text: str) -> bool:
        patterns = [
            "ratelimit",
            "rate limit",
            "too many requests",
            "resource exhausted",
            "resource_exhausted",
            "quota",
            "token",
            "429",
            "exceeded",
        ]
        return any(pattern in error_text for pattern in patterns)

    def _is_auth_error(self, error_text: str) -> bool:
        patterns = ["unauthorized", "permission", "forbidden", "invalid api key", "401", "403"]
        return any(pattern in error_text for pattern in patterns)

    def _is_model_unavailable_error(self, error_text: str) -> bool:
        patterns = ["model", "not found", "unsupported", "not available"]
        return "model" in error_text and any(pattern in error_text for pattern in patterns)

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

    def _build_gemini_prompt(
        self,
        *,
        text: str,
        role: str,
        level: str,
        sections: Dict[str, str],
        reference_date: str,
    ) -> str:
        role_family = detect_role_family(role or "")
        role_hint = self._role_prompt_hint(role_family)
        evidence_unit = self._role_evidence_unit(role)
        cv_text = text[:MAX_CV_TEXT_FOR_LLM]
        sections_json = json.dumps(sections, ensure_ascii=False)[:MAX_CV_TEXT_FOR_LLM]
        return f"""
You are a strict CV extraction engine.
Extract structured information from CV text for interview preparation.

Rules:
- Only extract information explicitly stated in the CV.
- Do not invent company names, metrics, timelines, or technologies.
- If information is missing, use empty values and add concise items to risk_points.
- probe_questions must be grounded in concrete claims from CV.
- Use this absolute reference date for all time reasoning: {reference_date}.
- If a timeline is on or before the reference date, do not label it as future.
- If dates are ambiguous, ask for clarification instead of asserting they are future.

Target role: {role}
Target level: {level}
Role family: {role_family}
Preferred evidence unit: {evidence_unit}
Role-specific priority:
{role_hint}

Return JSON object with these keys exactly:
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

    def _post_process_profile(self, data: Dict[str, Any], text: str, *, level: str, role: str) -> Dict[str, Any]:
        skills = data.get("skills") or []
        normalized_skills = []
        for skill in skills:
            value = str(skill).strip()
            if not value:
                continue
            canonical = self.skill_map.get(value.lower(), value)
            normalized_skills.append(canonical)
        data["skills"] = self._dedup_preserve_order(normalized_skills)[:20]
        data["achievements"] = self._dedup_preserve_order(
            [str(item).strip() for item in (data.get("achievements") or []) if str(item).strip()]
        )[:12]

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
