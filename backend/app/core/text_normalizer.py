import re
from typing import Dict, List, Tuple


_MULTI_SPACE_RE = re.compile(r"\s+")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([,.;:!?])")
_REPEATED_PUNCT_RE = re.compile(r"([,.;:!?])\1+")


def basic_normalize_text(raw_text: str) -> str:
    if not raw_text:
        return ""

    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\n", " ").strip()
    text = _MULTI_SPACE_RE.sub(" ", text)
    text = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", text)
    text = _REPEATED_PUNCT_RE.sub(r"\1", text)
    return text.strip()


def apply_alias_map(text: str, alias_map: Dict[str, str]) -> Tuple[str, List[str]]:
    updated_text = text
    corrections: List[str] = []

    for alias in sorted(alias_map.keys(), key=len, reverse=True):
        canonical = alias_map[alias]
        if not alias or not canonical:
            continue

        pattern = re.compile(rf"(?<!\w){re.escape(alias)}(?!\w)", re.IGNORECASE)
        updated_text, count = pattern.subn(canonical, updated_text)
        if count > 0 and alias.lower() != canonical.lower():
            corrections.append(f"{alias} -> {canonical} ({count})")

    return updated_text, corrections


def strip_filler_words(text: str, fillers: List[str]) -> Tuple[str, List[str]]:
    updated_text = text
    corrections: List[str] = []

    for filler in sorted(fillers, key=len, reverse=True):
        if not filler:
            continue
        pattern = re.compile(rf"(?<!\w){re.escape(filler)}(?!\w)", re.IGNORECASE)
        updated_text, count = pattern.subn(" ", updated_text)
        if count > 0:
            corrections.append(f"removed filler '{filler}' ({count})")

    updated_text = basic_normalize_text(updated_text)
    updated_text = updated_text.strip(" ,.;:")
    return updated_text, corrections


def detect_noise_text(text: str, *, min_words: int = 2) -> bool:
    if not text:
        return True

    words = [word for word in text.split(" ") if word]
    if len(words) < min_words:
        return True

    alpha_char_count = sum(1 for ch in text if ch.isalpha())
    return alpha_char_count == 0
