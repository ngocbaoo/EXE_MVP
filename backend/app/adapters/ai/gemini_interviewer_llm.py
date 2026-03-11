from typing import Any, Dict, List, Optional, Sequence

from app.core.output_parser import parse_model_output
from app.core.prompt_registry import PromptRegistry
from app.ports.llm_service import InterviewLLMPort
from app.schemas.llm import InterviewerTurnResult


DEFAULT_GEMINI_LLM_MODELS = ["gemini-2.5-flash", "gemini-2.5-flash-lite"]


class GeminiInterviewerLLM(InterviewLLMPort):
    def __init__(
        self,
        *,
        api_keys: Optional[Sequence[str]] = None,
        models: Optional[Sequence[str]] = None,
        prompt_registry: PromptRegistry | None = None,
    ):
        self.api_keys = [key.strip() for key in (api_keys or []) if key and key.strip()]
        parsed_models = [model.strip() for model in (models or []) if model and model.strip()]
        self.models = parsed_models or list(DEFAULT_GEMINI_LLM_MODELS)
        self.prompt_registry = prompt_registry or PromptRegistry()

    def _extract_response_text(self, response: Any) -> str:
        if hasattr(response, "text") and isinstance(response.text, str) and response.text.strip():
            return response.text.strip()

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
                        return part_text.strip()

        raise ValueError("Empty Gemini response text")

    def _error_text(self, exc: Exception) -> str:
        return f"{exc.__class__.__name__}: {exc}".lower()

    def _is_auth_error(self, error_text: str) -> bool:
        patterns = ["unauthorized", "permission", "forbidden", "invalid api key", "401", "403"]
        return any(pattern in error_text for pattern in patterns)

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

    def _build_prompt(self, context: Dict[str, Any], repair_instruction: Optional[str] = None) -> str:
        messages = self.prompt_registry.build_interviewer_messages(context)
        prompt_blocks = [f"{message['role'].upper()}:\n{message['content']}" for message in messages]
        if repair_instruction:
            prompt_blocks.append(f"USER:\n{repair_instruction}")
        return "\n\n".join(prompt_blocks)

    def _run_once(
        self,
        *,
        client: Any,
        model: str,
        prompt: str,
    ) -> str:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config={"response_mime_type": "application/json"},
        )
        return self._extract_response_text(response)

    def generate_next_turn(self, context: Dict[str, Any]) -> InterviewerTurnResult:
        if not self.api_keys:
            raise RuntimeError("GEMINI_API_KEYS is not configured for LLM_PROVIDER=gemini")

        try:
            from google import genai  # type: ignore
        except Exception as exc:
            raise RuntimeError("google-genai is not installed for Gemini LLM") from exc

        first_error: Exception | None = None
        for key_index, api_key in enumerate(self.api_keys, start=1):
            try:
                client = genai.Client(api_key=api_key)
            except Exception as exc:
                if first_error is None:
                    first_error = exc
                continue

            for model_index, model in enumerate(self.models):
                try:
                    raw_text = self._run_once(
                        client=client,
                        model=model,
                        prompt=self._build_prompt(context),
                    )
                    try:
                        return parse_model_output(raw_text, InterviewerTurnResult)
                    except Exception:
                        repaired_text = self._run_once(
                            client=client,
                            model=model,
                            prompt=self._build_prompt(
                                context,
                                repair_instruction=(
                                    "Return strictly one valid JSON object with all required fields only."
                                ),
                            ),
                        )
                        return parse_model_output(repaired_text, InterviewerTurnResult)
                except Exception as exc:
                    if first_error is None:
                        first_error = exc

                    error_text = self._error_text(exc)
                    if self._is_auth_error(error_text):
                        break

                    if self._is_quota_or_rate_limit_error(error_text):
                        continue

                    if model_index + 1 < len(self.models):
                        continue

        raise RuntimeError(
            f"Gemini interviewer failed after exhausting {len(self.api_keys)} key(s) x {len(self.models)} model(s)."
        ) from first_error
