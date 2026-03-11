import re
import unicodedata
from typing import List, Tuple

from app.core.role_mapping import detect_role_family


FORBIDDEN_PATTERNS = [
    r"\bton giao\b",
    r"\bchinh tri\b",
    r"\btinh trang hon nhan\b",
    r"\bsinh con\b",
    r"\bbenh\s*ly\b",
    r"\bCCCD\b",
    r"\bso tai khoan\b",
]


ASK_REPEAT_PATTERNS = [
    r"\bnhac lai\b",
    r"\bnoi lai\b",
    r"\blap lai\b",
    r"\blam on nhac lai\b",
    r"\bcould you repeat\b",
    r"\brepeat please\b",
]


SKIP_PATTERNS = [
    r"\bbo qua\b",
    r"\bskip\b",
    r"\bkhong biet\b",
    r"\bkhong ro\b",
    r"\bchua ro\b",
]


def _normalize_matching_text(text: str) -> str:
    lowered = text.strip().lower()
    normalized = unicodedata.normalize("NFD", lowered)
    normalized = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    return normalized


def classify_utterance_intent(transcript_text: str) -> str:
    normalized = _normalize_matching_text(transcript_text)
    if not normalized:
        return "silence"

    if any(re.search(pattern, normalized) for pattern in ASK_REPEAT_PATTERNS):
        return "ask_repeat"

    if any(re.search(pattern, normalized) for pattern in SKIP_PATTERNS):
        return "skip"

    word_count = len([word for word in normalized.split(" ") if word])
    if word_count <= 2:
        return "too_short"

    return "answer"


def sanitize_question_text(question: str) -> Tuple[str, List[str]]:
    raw = question.strip()
    issues: List[str] = []
    if not raw:
        return "", ["empty_question"]

    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    merged = " ".join(lines)

    if "?" in merged:
        merged = merged.split("?")[0].strip() + "?"
    elif not merged.endswith("?"):
        merged = merged.rstrip(". ") + "?"

    if len(merged) > 240:
        merged = merged[:240].rsplit(" ", 1)[0].strip()
        if not merged.endswith("?"):
            merged = merged + "?"
        issues.append("too_long_trimmed")

    lowered = merged.lower()
    for pattern in FORBIDDEN_PATTERNS:
        if re.search(pattern, lowered):
            issues.append("forbidden_topic")
            return "", issues

    return merged, issues


def fallback_question(
    stage: str,
    reason: str,
    *,
    role: str | None = None,
    evidence_unit: str | None = None,
) -> str:
    role_family = detect_role_family(role or "") if role else ""
    unit = (evidence_unit or "").strip().lower()
    if not unit:
        if role_family == "hr":
            unit = "experience"
        elif role_family == "marketing":
            unit = "campaign_case"
        else:
            unit = "project"

    if reason == "ask_repeat":
        return "Minh se nhac lai cau hoi truoc, ban co the chia se ro hon duoc khong?"
    if reason in {"too_short", "skip", "silence"}:
        if unit in {"experience", "campaign_case"}:
            return "Ban co the tra loi day du hon voi mot vi du thuc te hoac tinh huong cu the duoc khong?"
        return "Ban co the tra loi day du hon voi mot vi du cu the duoc khong?"
    if stage == "closing":
        return "Ban co cau hoi nao danh cho nha tuyen dung truoc khi ket thuc buoi phong van khong?"
    if stage == "intro":
        return "Ban hay gioi thieu ngan gon ve ban than va muc tieu ung tuyen hien tai nhe?"
    if stage == "cv_probe":
        if unit == "experience":
            return "Ban co the chia se mot kinh nghiem tieu bieu va cach ban xu ly tinh huong thuc te khong?"
        if unit == "campaign_case":
            return "Ban co the chia se mot campaign hoac case tieu bieu va ket qua dat duoc khong?"
        return "Ban co the mo ta ky hon mot du an tieu bieu trong CV va ket qua dat duoc khong?"
    if stage == "role_eval":
        if role_family == "hr":
            return "Neu gap xung dot giua hiring manager va ung vien, ban se xu ly va can bang the nao?"
        if role_family == "marketing":
            return "Khi KPI campaign giam, ban se uu tien dieu chinh kenh, thong diep hay ngan sach theo thu tu nao?"
        return "Neu gap mot bai toan thuc te trong vi tri nay, ban se tiep can va uu tien giai phap the nao?"
    return "Ban co the chia se them chi tiet de minh danh gia phu hop hon duoc khong?"
