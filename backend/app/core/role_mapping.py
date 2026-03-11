import re
import unicodedata


ROLE_FAMILIES = ("ai", "data", "frontend", "backend", "swe", "ba", "marketing", "hr")


def normalize_role_text(role: str) -> str:
    text = (role or "").strip().lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(char for char in text if unicodedata.category(char) != "Mn")
    text = re.sub(r"[^a-z0-9]+", " ", text).strip()
    return text


def detect_role_family(role: str) -> str:
    normalized = normalize_role_text(role)
    padded = f" {normalized} "

    if any(token in padded for token in (" ai ", " tri tue nhan tao ", " machine learning ", " ml ", " deep learning ")):
        return "ai"
    if any(token in padded for token in (" data ", " du lieu ", " analytics ", " analyst ", " bi ", " etl ")):
        return "data"
    if any(token in padded for token in (" frontend ", " front end ", " react ", " next js ", " ui ")):
        return "frontend"
    if any(token in padded for token in (" backend ", " back end ", " api ", " server ", " database ")):
        return "backend"
    if any(token in padded for token in (" swe ", " software engineer ", " ky su phan mem ", " developer ", " fullstack ")):
        return "swe"
    if any(token in padded for token in (" ba ", " business analyst ", " phan tich nghiep vu ")):
        return "ba"
    if any(token in padded for token in (" marketing ", " growth ", " brand ", " performance ", " digital ")):
        return "marketing"
    if any(token in padded for token in (" hr ", " nhan su ", " recruit ", " talent acquisition ", " tuyen dung ")):
        return "hr"

    return "swe"
