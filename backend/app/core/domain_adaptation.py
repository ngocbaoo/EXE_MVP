import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from app.core.role_mapping import detect_role_family
from app.core.text_normalizer import (
    apply_alias_map,
    basic_normalize_text,
    detect_noise_text,
    strip_filler_words,
)
from app.domain.entities.session import Session
from app.domain.entities.turn import Turn


@dataclass
class TranscriptNormalizationResult:
    raw_text: str
    normalized_text: str
    corrections: List[str]
    is_noise: bool


class DomainAdaptationService:
    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = data_dir or (Path(__file__).resolve().parents[1] / "data")
        self.lexicon_dir = self.data_dir / "domain_lexicon"

        self.global_terms = self._load_terms("global_terms.json")
        self.it_terms = self._load_terms("it_terms.json")
        self.ai_terms = self._load_terms("ai_terms.json")
        self.data_terms = self._load_terms("data_terms.json")
        self.frontend_terms = self._load_terms("frontend_terms.json")
        self.backend_terms = self._load_terms("backend_terms.json")
        self.hr_terms = self._load_terms("hr_terms.json")
        self.ba_terms = self._load_terms("ba_terms.json")
        self.marketing_terms = self._load_terms("marketing_terms.json")

        role_kb_path = self.data_dir / "role_kb.json"
        self.role_kb = self._load_json(role_kb_path) if role_kb_path.exists() else {}

        normalization_rules = self._load_json(self.data_dir / "normalization_rules.json")
        aliases = normalization_rules.get("aliases", {})
        self.alias_map = {
            str(alias).strip().lower(): str(canonical).strip()
            for alias, canonical in aliases.items()
            if str(alias).strip() and str(canonical).strip()
        }
        self.fillers = [
            str(word).strip().lower()
            for word in normalization_rules.get("fillers", [])
            if str(word).strip()
        ]
        self.noise_tokens = {
            str(token).strip().lower()
            for token in normalization_rules.get("noise_tokens", [])
            if str(token).strip()
        }

    def _load_json(self, path: Path) -> Dict:
        with open(path, "r", encoding="utf-8-sig") as file:
            data = json.load(file)
            return data if isinstance(data, dict) else {}

    def _load_terms(self, file_name: str) -> List[str]:
        path = self.lexicon_dir / file_name
        if not path.exists():
            return []
        payload = self._load_json(path)
        values = payload.get("terms", [])
        terms: List[str] = []
        for value in values:
            term = str(value).strip()
            if term:
                terms.append(term)
        return terms

    def _role_lexicon(self, role: str) -> List[str]:
        role_family = detect_role_family(role)
        terms: List[str] = []

        if role_family in {"swe", "frontend", "backend"}:
            terms.extend(self.it_terms)
        if role_family == "ai":
            terms.extend(self.ai_terms)
            terms.extend(self.data_terms)
            terms.extend(self.it_terms)
        if role_family == "data":
            terms.extend(self.data_terms)
            terms.extend(self.it_terms)
        if role_family == "frontend":
            terms.extend(self.frontend_terms)
            terms.extend(self.it_terms)
        if role_family == "backend":
            terms.extend(self.backend_terms)
            terms.extend(self.it_terms)
        if role_family == "hr":
            terms.extend(self.hr_terms)
        if role_family == "ba":
            terms.extend(self.ba_terms)
        if role_family == "marketing":
            terms.extend(self.marketing_terms)

        kb_key = role_family
        kb_payload = self.role_kb.get("roles", {}).get(kb_key, {})
        if isinstance(kb_payload, dict):
            core_skills = kb_payload.get("core_skills", [])
            if isinstance(core_skills, list):
                terms.extend(str(skill).strip() for skill in core_skills if str(skill).strip())

        return terms

    def _extract_cv_terms(self, session: Optional[Session]) -> List[str]:
        if not session or not session.cv_profile_json:
            return []

        cv_profile = session.cv_profile_json
        terms: List[str] = []

        def _extend(values: Iterable[str]):
            for value in values:
                cleaned = str(value).strip()
                if cleaned:
                    terms.append(cleaned)

        skills = cv_profile.get("skills", [])
        if isinstance(skills, list):
            _extend(skills)

        projects = cv_profile.get("projects", [])
        if isinstance(projects, list):
            for project in projects:
                if not isinstance(project, dict):
                    continue
                name = project.get("name")
                if isinstance(name, str):
                    terms.append(name.strip())
                tech_stack = project.get("tech_stack", [])
                if isinstance(tech_stack, list):
                    _extend(tech_stack)

        experience = cv_profile.get("experience", [])
        if isinstance(experience, list):
            for item in experience:
                if not isinstance(item, dict):
                    continue
                for field_name in ("company", "title"):
                    value = item.get(field_name)
                    if isinstance(value, str):
                        terms.append(value.strip())

        education = cv_profile.get("education", [])
        if isinstance(education, list):
            for item in education:
                if not isinstance(item, dict):
                    continue
                school = item.get("school")
                if isinstance(school, str):
                    terms.append(school.strip())

        return terms

    def _extract_recent_turn_terms(self, recent_turns: List[Turn]) -> List[str]:
        terms: List[str] = []
        token_pattern = re.compile(r"[A-Za-z0-9][A-Za-z0-9+\-./#]{1,30}")

        for turn in recent_turns[-5:]:
            raw_text = " ".join(
                value
                for value in (turn.answer_transcript or "", turn.assistant_text or "", turn.question_text or "")
                if value
            )
            for token in token_pattern.findall(raw_text):
                has_domain_shape = any(char in token for char in (".", "+", "/", "#", "-")) or token.isupper()
                if has_domain_shape or any(char.isupper() for char in token[1:]):
                    terms.append(token)

        return terms

    def _dedup_terms(self, values: Iterable[str], max_terms: int) -> List[str]:
        result: List[str] = []
        seen = set()
        for value in values:
            term = str(value).strip()
            if not term:
                continue
            key = term.lower()
            if key in seen:
                continue
            seen.add(key)
            result.append(term)
            if len(result) >= max_terms:
                break
        return result

    def collect_session_terms(
        self,
        *,
        session: Optional[Session],
        recent_turns: Optional[List[Turn]] = None,
        role_hint: Optional[str] = None,
        max_terms: int = 32,
    ) -> List[str]:
        recent_turns = recent_turns or []
        role_name = role_hint or (session.role if session else "")

        terms: List[str] = []
        terms.extend(self.global_terms)
        if role_name:
            terms.extend(self._role_lexicon(role_name))
        terms.extend(self._extract_cv_terms(session))
        terms.extend(self._extract_recent_turn_terms(recent_turns))

        return self._dedup_terms(terms, max_terms=max_terms)

    def normalize_transcript(
        self,
        raw_text: str,
        *,
        session_terms: Optional[List[str]] = None,
    ) -> TranscriptNormalizationResult:
        text = basic_normalize_text(raw_text)

        runtime_aliases = dict(self.alias_map)
        for term in session_terms or []:
            lowered = term.lower().strip()
            if lowered and lowered not in runtime_aliases and lowered != term:
                runtime_aliases[lowered] = term

        text, alias_corrections = apply_alias_map(text, runtime_aliases)
        text, filler_corrections = strip_filler_words(text, self.fillers)
        text = basic_normalize_text(text)

        lowered_text = text.lower()
        is_noise = detect_noise_text(text) or lowered_text in self.noise_tokens
        corrections = alias_corrections + filler_corrections

        return TranscriptNormalizationResult(
            raw_text=raw_text,
            normalized_text=text,
            corrections=corrections,
            is_noise=is_noise,
        )
