import re
import unicodedata
from collections import Counter
from typing import List


BULLET_CHARS = ["•", "▪", "●", "◦", "‣", "∙", "·", "*", "–", "—"]


def _remove_repeated_header_footer(lines: List[str]) -> List[str]:
    cleaned = [line.strip() for line in lines]
    non_empty = [line for line in cleaned if line]
    counts = Counter(non_empty)

    filtered: List[str] = []
    for line in cleaned:
        if not line:
            filtered.append("")
            continue
        is_probably_header_footer = counts[line] >= 3 and len(line) <= 80
        if is_probably_header_footer:
            continue
        filtered.append(line)
    return filtered


def normalize_cv_text(raw_text: str) -> str:
    if not raw_text:
        return ""

    text = unicodedata.normalize("NFKC", raw_text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\t", " ")

    for bullet in BULLET_CHARS:
        text = text.replace(bullet, "-")

    # Normalize dash variants in date ranges.
    text = re.sub(r"\s*[–—]\s*", " - ", text)

    lines = [re.sub(r"[ ]{2,}", " ", line).strip() for line in text.split("\n")]
    lines = _remove_repeated_header_footer(lines)

    normalized_lines: List[str] = []
    previous_empty = False
    for line in lines:
        if not line:
            if previous_empty:
                continue
            normalized_lines.append("")
            previous_empty = True
            continue
        normalized_lines.append(line)
        previous_empty = False

    return "\n".join(normalized_lines).strip()
