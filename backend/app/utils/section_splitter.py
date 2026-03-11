import json
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


try:
    from rapidfuzz import fuzz  # type: ignore
except Exception:  # pragma: no cover - optional dependency.
    fuzz = None


DEFAULT_SECTION_HEADERS_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "cv_section_headers.json"
)


@dataclass
class SectionSplitResult:
    sections: Dict[str, str]
    warnings: List[str] = field(default_factory=list)


def _load_section_headers(config_path: Optional[Path] = None) -> Dict[str, List[str]]:
    path = config_path or DEFAULT_SECTION_HEADERS_PATH
    with open(path, "r", encoding="utf-8-sig") as f:
        data = json.load(f)
    return {
        str(section): [_normalize_header_line(str(alias)) for alias in aliases]
        for section, aliases in data.items()
    }


def _normalize_header_line(line: str) -> str:
    lowered = line.strip().lower().strip(":").strip("-").strip()
    lowered = unicodedata.normalize("NFD", lowered)
    lowered = "".join(char for char in lowered if unicodedata.category(char) != "Mn")
    return lowered


def _match_section(line: str, section_headers: Dict[str, List[str]]) -> Optional[str]:
    normalized_line = _normalize_header_line(line)
    if not normalized_line or len(normalized_line) > 80:
        return None

    for section, aliases in section_headers.items():
        if normalized_line in aliases:
            return section

    if fuzz is not None:
        best_score = 0
        best_section: Optional[str] = None
        for section, aliases in section_headers.items():
            for alias in aliases:
                score = int(fuzz.ratio(normalized_line, alias))
                if score > best_score:
                    best_score = score
                    best_section = section
        if best_section and best_score >= 88:
            return best_section

    return None


def split_sections(text: str) -> SectionSplitResult:
    section_headers = _load_section_headers()
    current_section = "other"
    sections_buffer: Dict[str, List[str]] = {current_section: []}

    for raw_line in text.split("\n"):
        line = raw_line.strip()
        if not line:
            if sections_buffer[current_section]:
                sections_buffer[current_section].append("")
            continue

        matched = _match_section(line, section_headers)
        if matched:
            current_section = matched
            sections_buffer.setdefault(current_section, [])
            continue

        sections_buffer.setdefault(current_section, []).append(line)

    final_sections: Dict[str, str] = {}
    for section, lines in sections_buffer.items():
        joined = "\n".join(lines).strip()
        if joined:
            final_sections[section] = joined

    warnings: List[str] = []
    if len(final_sections) <= 1:
        warnings.append("Section split coverage is low; using mostly raw text.")

    return SectionSplitResult(sections=final_sections, warnings=warnings)
