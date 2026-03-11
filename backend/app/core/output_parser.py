import json
import re
from typing import Any, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError


ModelT = TypeVar("ModelT", bound=BaseModel)


def _strip_code_fence(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _extract_json_object(raw_text: str) -> str:
    cleaned = _strip_code_fence(raw_text)
    if cleaned.startswith("{") and cleaned.endswith("}"):
        return cleaned
    match = re.search(r"\{[\s\S]*\}", cleaned)
    if not match:
        raise ValueError("Could not find JSON object in model output")
    return match.group(0)


def parse_model_output(raw_text: str, schema: Type[ModelT]) -> ModelT:
    payload = json.loads(_extract_json_object(raw_text))
    return schema.model_validate(payload)


def parse_model_output_with_fallback(
    raw_text: str,
    schema: Type[ModelT],
    fallback: Optional[ModelT] = None,
) -> ModelT:
    try:
        return parse_model_output(raw_text, schema)
    except (json.JSONDecodeError, ValidationError, ValueError):
        if fallback is None:
            raise
        return fallback


def extract_text_from_chat_completion(response: Any) -> str:
    choices = getattr(response, "choices", None)
    if not choices:
        return ""
    message = choices[0].message
    content = getattr(message, "content", None)
    return content if isinstance(content, str) else ""
