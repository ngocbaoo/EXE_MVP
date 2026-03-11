from typing import Any, Dict, List

from app.core.output_parser import extract_text_from_chat_completion, parse_model_output
from app.core.prompt_registry import PromptRegistry
from app.ports.llm_service import InterviewLLMPort
from app.schemas.llm import InterviewerTurnResult


class OpenAIInterviewerLLM(InterviewLLMPort):
    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gpt-4o-mini",
        prompt_registry: PromptRegistry | None = None,
    ):
        self.api_key = api_key
        self.model = model
        self.prompt_registry = prompt_registry or PromptRegistry()
        self._client = None

    def _get_client(self):
        if self._client is None:
            from openai import OpenAI  # type: ignore

            self._client = OpenAI(api_key=self.api_key)
        return self._client

    def _request(self, messages: List[Dict[str, str]]):
        return self._get_client().chat.completions.create(
            model=self.model,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=messages,
        )

    def generate_next_turn(self, context: Dict[str, Any]) -> InterviewerTurnResult:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured for LLM_PROVIDER=openai")

        messages = self.prompt_registry.build_interviewer_messages(context)
        response = self._request(messages)
        raw_text = extract_text_from_chat_completion(response)
        try:
            return parse_model_output(raw_text, InterviewerTurnResult)
        except Exception:
            repair_messages = messages + [
                {"role": "assistant", "content": raw_text},
                {
                    "role": "user",
                    "content": "Return strictly one valid JSON object with all required fields only.",
                },
            ]
            repaired = self._request(repair_messages)
            repaired_text = extract_text_from_chat_completion(repaired)
            return parse_model_output(repaired_text, InterviewerTurnResult)
