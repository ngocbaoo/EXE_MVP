from __future__ import annotations

from typing import Any, Dict

from app.core.role_mapping import detect_role_family
from app.domain.enums import SessionStatus


class SessionStateMachine:
    _transitions = {
        SessionStatus.CREATED: [SessionStatus.CV_UPLOADED, SessionStatus.IN_PROGRESS, SessionStatus.FAILED],
        SessionStatus.CV_UPLOADED: [SessionStatus.IN_PROGRESS, SessionStatus.FAILED],
        SessionStatus.IN_PROGRESS: [SessionStatus.COMPLETED, SessionStatus.FAILED],
        SessionStatus.COMPLETED: [],
        SessionStatus.FAILED: [],
    }

    @classmethod
    def can_transition(cls, current: SessionStatus, next_state: SessionStatus) -> bool:
        allowed = cls._transitions.get(current, [])
        return next_state in allowed


class InterviewRules:
    LEVEL_INTERN = "intern"
    LEVEL_FRESHER = "fresher"
    LEVEL_JUNIOR = "junior"

    LEVEL_DEFAULT = LEVEL_JUNIOR

    # Hard safety caps by level.
    HARD_CAP_BY_LEVEL = {
        LEVEL_INTERN: 5,
        LEVEL_FRESHER: 6,
        LEVEL_JUNIOR: 7,
    }

    LEVEL_PROFILES: dict[str, dict[str, float | int]] = {
        LEVEL_INTERN: {
            "min_evidence_count": 1,
            "depth_threshold": 0.45,
            "target_close_coverage": 0.60,
            "target_end_coverage": 0.65,
            "max_same_focus_streak": 2,
            "min_turns": 4,
            "hard_cap": HARD_CAP_BY_LEVEL[LEVEL_INTERN],
        },
        LEVEL_FRESHER: {
            "min_evidence_count": 2,
            "depth_threshold": 0.55,
            "target_close_coverage": 0.70,
            "target_end_coverage": 0.75,
            "max_same_focus_streak": 3,
            "min_turns": 5,
            "hard_cap": HARD_CAP_BY_LEVEL[LEVEL_FRESHER],
        },
        LEVEL_JUNIOR: {
            "min_evidence_count": 2,
            "depth_threshold": 0.65,
            "target_close_coverage": 0.80,
            "target_end_coverage": 0.85,
            "max_same_focus_streak": 3,
            "min_turns": 6,
            "hard_cap": HARD_CAP_BY_LEVEL[LEVEL_JUNIOR],
        },
    }

    @staticmethod
    def is_session_complete(current_turn: int, max_turns: int) -> bool:
        return current_turn >= max_turns

    @classmethod
    def normalize_level(cls, level: str | None) -> str:
        text = str(level or "").strip().lower()
        return text if text in cls.LEVEL_PROFILES else cls.LEVEL_DEFAULT

    @classmethod
    def resolve_level_profile(cls, level: str | None) -> dict[str, float | int]:
        normalized = cls.normalize_level(level)
        profile = cls.LEVEL_PROFILES.get(normalized, cls.LEVEL_PROFILES[cls.LEVEL_DEFAULT])
        return dict(profile)

    @classmethod
    def resolve_hard_cap(cls, level: str | None) -> int:
        profile = cls.resolve_level_profile(level)
        return int(profile.get("hard_cap", cls.HARD_CAP_BY_LEVEL[cls.LEVEL_DEFAULT]))

    @classmethod
    def resolve_topic_threshold(
        cls,
        *,
        role: str,
        level: str | None,
        topic_id: str,
        role_kb: Dict[str, Any] | None = None,
    ) -> dict[str, float | int]:
        base = cls.resolve_level_profile(level)
        role_kb = role_kb or {}

        role_family = detect_role_family(role or "")
        roles_section = role_kb.get("roles", {}) if isinstance(role_kb, dict) else {}
        role_entry = roles_section.get(role_family, {}) if isinstance(roles_section, dict) else {}
        levels_entry = role_entry.get("levels", {}) if isinstance(role_entry, dict) else {}
        level_entry = levels_entry.get(cls.normalize_level(level), {}) if isinstance(levels_entry, dict) else {}
        level_thresholds = level_entry.get("topic_thresholds", {}) if isinstance(level_entry, dict) else {}
        agenda = level_entry.get("agenda", []) if isinstance(level_entry, dict) else []

        merged = dict(base)
        if isinstance(level_thresholds, dict):
            merged.update({k: v for k, v in level_thresholds.items() if isinstance(v, (int, float))})

        if isinstance(agenda, list):
            for item in agenda:
                if not isinstance(item, dict):
                    continue
                if str(item.get("topic_id", "")).strip() != topic_id:
                    continue
                for key in ("min_evidence_count", "depth_threshold"):
                    value = item.get(key)
                    if isinstance(value, (int, float)):
                        merged[key] = value
                break

        return {
            "min_evidence_count": int(merged.get("min_evidence_count", 1)),
            "depth_threshold": float(merged.get("depth_threshold", 0.45)),
            "target_close_coverage": float(merged.get("target_close_coverage", 0.7)),
            "target_end_coverage": float(merged.get("target_end_coverage", 0.8)),
            "max_same_focus_streak": int(merged.get("max_same_focus_streak", 2)),
            "min_turns": int(merged.get("min_turns", 4)),
            "hard_cap": int(merged.get("hard_cap", cls.HARD_CAP_BY_LEVEL[cls.LEVEL_DEFAULT])),
        }
