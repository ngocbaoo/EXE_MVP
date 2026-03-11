from typing import List, Optional, Tuple

from app.core.domain_adaptation import DomainAdaptationService
from app.domain.entities.session import Session
from app.domain.entities.turn import Turn


class BuildSTTPromptUseCase:
    PROMPT_VERSION = "stt_prompt_v1"

    def __init__(self, domain_adaptation: DomainAdaptationService):
        self.domain_adaptation = domain_adaptation

    def execute(
        self,
        *,
        session: Optional[Session],
        recent_turns: Optional[List[Turn]] = None,
        role_hint: Optional[str] = None,
        language: str = "vi",
        browser_interim: Optional[str] = None,
    ) -> Tuple[str, str]:
        recent_turns = recent_turns or []
        role_label = role_hint or (session.role if session else "") or "general"
        prompt_terms = self.domain_adaptation.collect_session_terms(
            session=session,
            recent_turns=recent_turns,
            role_hint=role_hint,
            max_terms=24,
        )

        lines: List[str] = [
            "Cuoc hoi thoai phong van bang tieng Viet, co the xen thuat ngu tieng Anh.",
            f"Vi tri ung tuyen: {role_label}.",
            f"Ma ngon ngu uu tien: {language}.",
            "Giu nguyen acronym va ten cong nghe khi co the.",
        ]

        if prompt_terms:
            lines.append(f"Tu khoa quan trong: {', '.join(prompt_terms)}.")

        if browser_interim and browser_interim.strip():
            preview = browser_interim.strip().replace("\n", " ")[:180]
            lines.append(f"Goi y interim tu trinh duyet (co the nhieu): {preview}.")

        lines.append("Chi tra ve transcript sach.")
        return " ".join(lines), self.PROMPT_VERSION
