from typing import Any, Dict, Protocol

from app.schemas.llm import EvaluatorReportResult, InterviewerTurnResult

class InterviewLLMPort(Protocol):
    def generate_next_turn(self, context: Dict[str, Any]) -> InterviewerTurnResult:
        ...

class EvaluatorLLMPort(Protocol):
    def generate_final_report(self, context: Dict[str, Any]) -> EvaluatorReportResult:
        ...
