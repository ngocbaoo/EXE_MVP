from typing import Any, Dict

from app.ports.llm_service import EvaluatorLLMPort
from app.schemas.llm import EvaluatorReportResult

class MockEvaluatorLLM(EvaluatorLLMPort):
    def generate_final_report(self, context: Dict[str, Any]) -> EvaluatorReportResult:
        return EvaluatorReportResult(
            overall_score=85,
            dimension_scores={
                "communication": 84,
                "clarity": 83,
                "confidence": 82,
                "relevance": 86,
                "problem_solving": 85,
                "role_fit": 84,
            },
            strengths=["Giao tiếp rõ ràng", "Nền tảng chuyên môn cơ bản tốt"],
            weaknesses=["Cần đưa thêm ví dụ và số liệu cụ thể"],
            red_flags=[],
            improvement_plan=[
                "Dùng cấu trúc STAR cho câu trả lời tình huống.",
                "Định lượng tác động bằng các chỉ số cụ thể.",
            ],
            sample_better_answers=[
                "Em đã giảm độ trễ API khoảng 32% bằng profiling bottleneck và thêm caching.",
            ],
            final_summary="Tổng thể ổn cho nhóm junior, cần tăng chiều sâu bằng chứng khi trả lời.",
        )
