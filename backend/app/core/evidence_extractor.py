from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, Iterable, List, Optional

from app.core.role_mapping import detect_role_family


BUSINESS_SIGNAL_ALIASES: dict[str, list[str]] = {
    "HAS_CAMPAIGN_KPIS": ["HAS_METRIC"],
    "HAS_HIRING_PIPELINE_METRICS": ["HAS_METRIC"],
    "HAS_CHANNEL_MIX": ["HAS_CAMPAIGN", "HAS_TOOL"],
    "HAS_BUDGET_ALLOCATION": ["HAS_TRADEOFF", "HAS_METRIC"],
    "HAS_EXPERIMENTATION": ["HAS_TRADEOFF", "HAS_RESULT"],
    "HAS_CONFLICT_RESOLUTION": ["HAS_TRADEOFF", "HAS_STAKEHOLDER"],
    "HAS_CANDIDATE_EXPERIENCE": ["HAS_STAKEHOLDER"],
    "HAS_FULL_CYCLE": ["HAS_SOURCING", "HAS_RESULT"],
    "HAS_EVENT_ORGANIZATION": ["HAS_STAKEHOLDER", "HAS_RESULT"],
    "HAS_MARKETING_EXPERIENCE": ["HAS_EXPERIENCE"],
    "HAS_HR_EXPERIENCE": ["HAS_EXPERIENCE"],
}


EXPERIENCE_HINT_KEYWORDS = ("kinh nghiem", "experience", "internship", "thuc tap", "clb", "club")


def _normalize_text(text: str) -> str:
    lowered = (text or "").strip().lower()
    normalized = unicodedata.normalize("NFD", lowered)
    normalized = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    normalized = re.sub(r"[^a-z0-9%+#. ]+", " ", normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def _dedup_preserve_order(values: Iterable[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        cleaned = (value or "").strip()
        if not cleaned:
            continue
        key = cleaned.upper()
        if key in seen:
            continue
        seen.add(key)
        result.append(key)
    return result


def _build_project_hints(cv_profile: Dict[str, Any]) -> list[str]:
    hints: list[str] = []
    projects = cv_profile.get("projects", []) if isinstance(cv_profile, dict) else []
    for project in projects:
        if not isinstance(project, dict):
            continue
        name = project.get("name")
        if isinstance(name, str) and name.strip():
            hints.append(name.strip())
    return hints


def _build_experience_hints(cv_profile: Dict[str, Any]) -> list[str]:
    hints: list[str] = []
    if not isinstance(cv_profile, dict):
        return hints

    experience_keys = ("experience", "work_experience", "employment_history", "activities", "clubs")
    for key in experience_keys:
        items = cv_profile.get(key, [])
        if not isinstance(items, list):
            continue
        for item in items:
            if isinstance(item, str) and item.strip():
                hints.append(item.strip())
                continue
            if not isinstance(item, dict):
                continue
            for field in ("title", "role", "position", "company", "organization", "summary", "description", "name"):
                value = item.get(field)
                if isinstance(value, str) and value.strip():
                    hints.append(value.strip())
    return hints


def _pattern_hit(normalized_text: str, pattern: str) -> bool:
    normalized_pattern = _normalize_text(pattern)
    if not normalized_pattern:
        return False
    return normalized_pattern in normalized_text


def _add_signal(
    *,
    signal: str,
    signal_defs: Dict[str, Dict[str, Any]],
    signal_hits: list[str],
    seen: set[str],
    weighted_total: float,
    apply_weight: bool = True,
) -> float:
    signal_key = str(signal).upper()
    if not signal_key or signal_key in seen:
        return weighted_total

    seen.add(signal_key)
    signal_hits.append(signal_key)

    if not apply_weight:
        return weighted_total

    config = signal_defs.get(signal_key, {})
    if isinstance(config, dict):
        weight = config.get("weight", 0.0)
        if isinstance(weight, (int, float)):
            return weighted_total + float(weight)
    return weighted_total


def extract_evidence_profile(
    *,
    transcript_text: str,
    role_kb: Dict[str, Any],
    cv_profile: Optional[Dict[str, Any]] = None,
    role: Optional[str] = None,
    role_family: Optional[str] = None,
) -> Dict[str, Any]:
    cv_profile = cv_profile or {}
    normalized_text = _normalize_text(transcript_text)
    role_family_key = (role_family or detect_role_family(role or "")).strip().lower()

    raw_defs = role_kb.get("depth_signal_definitions", {}) if isinstance(role_kb, dict) else {}
    signal_defs: dict[str, dict[str, Any]] = {}
    if isinstance(raw_defs, dict):
        for key, value in raw_defs.items():
            if isinstance(value, dict):
                signal_defs[str(key).upper()] = value

    signal_hits: list[str] = []
    seen_signals: set[str] = set()
    weighted_total = 0.0

    for signal, config in signal_defs.items():
        patterns = config.get("patterns", []) if isinstance(config, dict) else []
        if not isinstance(patterns, list):
            continue
        if not any(_pattern_hit(normalized_text, pattern) for pattern in patterns if isinstance(pattern, str)):
            continue
        weighted_total = _add_signal(
            signal=signal,
            signal_defs=signal_defs,
            signal_hits=signal_hits,
            seen=seen_signals,
            weighted_total=weighted_total,
            apply_weight=True,
        )

    # CV-aware hint for project evidence.
    has_project_hint = any(_pattern_hit(normalized_text, hint) for hint in _build_project_hints(cv_profile))
    if has_project_hint or "project" in normalized_text or "du an" in normalized_text:
        weighted_total = _add_signal(
            signal="HAS_PROJECT",
            signal_defs=signal_defs,
            signal_hits=signal_hits,
            seen=seen_signals,
            weighted_total=weighted_total,
            apply_weight=True,
        )

    # HR/Marketing should prioritize experience/case evidence, not only project wording.
    has_experience_hint = any(_pattern_hit(normalized_text, hint) for hint in _build_experience_hints(cv_profile))
    has_experience_keyword = any(keyword in normalized_text for keyword in EXPERIENCE_HINT_KEYWORDS)
    if role_family_key in {"hr", "marketing"} and (has_experience_hint or has_experience_keyword):
        weighted_total = _add_signal(
            signal="HAS_EXPERIENCE",
            signal_defs=signal_defs,
            signal_hits=signal_hits,
            seen=seen_signals,
            weighted_total=weighted_total,
            apply_weight=True,
        )
        role_specific_experience = "HAS_HR_EXPERIENCE" if role_family_key == "hr" else "HAS_MARKETING_EXPERIENCE"
        weighted_total = _add_signal(
            signal=role_specific_experience,
            signal_defs=signal_defs,
            signal_hits=signal_hits,
            seen=seen_signals,
            weighted_total=weighted_total,
            apply_weight=True,
        )

    alias_tags: list[str] = []
    for tag in signal_hits:
        alias_tags.extend(BUSINESS_SIGNAL_ALIASES.get(tag, []))

    evidence_tags = _dedup_preserve_order(signal_hits + alias_tags)

    depth_tags: list[str] = []
    evidence_set = set(evidence_tags)
    if evidence_set.intersection({"HAS_TRADEOFF", "HAS_CONFLICT_RESOLUTION", "HAS_BUDGET_ALLOCATION"}):
        depth_tags.append("TRADEOFF")
    if evidence_set.intersection({"HAS_RESULT", "HAS_EVENT_ORGANIZATION", "HAS_EXPERIMENTATION"}):
        depth_tags.append("RESULT")
    if "HAS_REFLECTION" in evidence_set:
        depth_tags.append("REFLECTION")
    if evidence_set.intersection({"HAS_METRIC", "HAS_CAMPAIGN_KPIS", "HAS_HIRING_PIPELINE_METRICS"}):
        depth_tags.append("METRIC")
    if evidence_set.intersection({"HAS_TOOL", "HAS_CHANNEL_MIX"}):
        depth_tags.append("TOOL")
    if "HAS_PROJECT" in evidence_set:
        depth_tags.append("PROJECT")
    if evidence_set.intersection({"HAS_EXPERIENCE", "HAS_HR_EXPERIENCE", "HAS_MARKETING_EXPERIENCE"}):
        depth_tags.append("EXPERIENCE")
    if evidence_set.intersection({"HAS_CAMPAIGN", "HAS_CAMPAIGN_KPIS", "HAS_CHANNEL_MIX"}):
        depth_tags.append("CAMPAIGN")

    depth_score = max(0.0, min(1.0, weighted_total))
    return {
        "evidence_tags": evidence_tags,
        "depth_tags": _dedup_preserve_order(depth_tags),
        "depth_score": round(depth_score, 3),
    }


def suggest_topic_from_agenda(
    *,
    agenda: List[Dict[str, Any]],
    evidence_tags: List[str],
    default_topic_id: Optional[str] = None,
) -> Optional[str]:
    if not agenda:
        return default_topic_id
    normalized_tags = {tag.upper() for tag in evidence_tags}
    best_topic: Optional[str] = None
    best_score = -1.0
    for topic in agenda:
        if not isinstance(topic, dict):
            continue
        topic_id = topic.get("topic_id")
        if not isinstance(topic_id, str) or not topic_id.strip():
            continue
        depth_signals = topic.get("depth_signals", [])
        if not isinstance(depth_signals, list):
            depth_signals = []
        overlap = len([signal for signal in depth_signals if str(signal).upper() in normalized_tags])
        weight = topic.get("weight", 1)
        if not isinstance(weight, (int, float)):
            weight = 1
        score = overlap * float(weight)
        if score > best_score:
            best_score = score
            best_topic = topic_id
    if best_score <= 0:
        return default_topic_id
    return best_topic
