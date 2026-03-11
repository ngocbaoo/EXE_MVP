from pathlib import Path
from typing import Any, Dict, List

from app.core.role_mapping import detect_role_family


class PromptRegistry:
    def __init__(self, data_dir: Path | None = None):
        self.data_dir = data_dir or (Path(__file__).resolve().parents[1] / "data")
        self.prompts_dir = self.data_dir / "interview_prompts"
        self.rubrics_dir = self.data_dir / "rubrics"

    def _read_text(self, path: Path, fallback: str) -> str:
        if not path.exists():
            return fallback
        return path.read_text(encoding="utf-8").strip()

    def _detect_role_family(self, role: str) -> str:
        return detect_role_family(role)

    def load_role_prompt(self, role: str, language: str = "vi") -> str:
        role_family = self._detect_role_family(role)
        path = self.prompts_dir / f"role_{role_family}_{language}.txt"
        return self._read_text(path, "Tập trung vào độ phù hợp vị trí, chiều sâu bằng chứng và tác động thực tế.")

    def load_system_interviewer_prompt(self, language: str = "vi") -> str:
        path = self.prompts_dir / f"system_interviewer_{language}.txt"
        return self._read_text(
            path,
            "Bạn là nhà tuyển dụng chuyên nghiệp. Mỗi lượt chỉ hỏi một câu chính và chỉ trả về JSON hợp lệ.",
        )

    def load_system_evaluator_prompt(self, language: str = "vi") -> str:
        path = self.prompts_dir / f"system_evaluator_{language}.txt"
        return self._read_text(
            path,
            "Bạn là người đánh giá phỏng vấn. Chỉ trả về báo cáo JSON hợp lệ.",
        )

    def load_rubric(self, role: str, level: str) -> Dict[str, Any]:
        role_family = self._detect_role_family(role)
        level_raw = (level or "junior").strip().lower()
        if "intern" in level_raw:
            level_key = "intern"
        elif "fresher" in level_raw:
            level_key = "fresher"
        elif "junior" in level_raw:
            level_key = "junior"
        else:
            level_key = "junior"

        candidate_paths = [
            self.rubrics_dir / f"{role_family}_{level_key}.json",
            self.rubrics_dir / f"{role_family}_junior.json",
            # Backward compatibility for previous data naming.
            self.rubrics_dir / f"da_{level_key}.json",
            self.rubrics_dir / "da_fresher.json",
            self.rubrics_dir / "swe_junior.json",
        ]

        path = next((item for item in candidate_paths if item.exists()), None)
        if path is None:
            return {
                "dimensions": {
                    "communication": {"weight": 0.2},
                    "clarity": {"weight": 0.2},
                    "relevance": {"weight": 0.2},
                    "problem_solving": {"weight": 0.2},
                    "role_fit": {"weight": 0.2},
                },
                "red_flags": [],
            }
        import json

        return json.loads(path.read_text(encoding="utf-8-sig"))

    def build_interviewer_messages(self, context: Dict[str, Any]) -> List[Dict[str, str]]:
        session = context.get("session", {})
        role = session.get("role", "")
        language = session.get("language", "vi")
        system_prompt = self.load_system_interviewer_prompt(language=language)
        role_prompt = self.load_role_prompt(role=role, language=language)

        instructions = {
            "required_schema": {
                "next_question_text": "string",
                "stage": "string",
                "question_type": "string",
                "focus_area": "string",
                "topic_id_suggested": "string|null",
                "evidence_tags_suggested": ["string"],
                "depth_tags_suggested": ["string"],
                "reasoning_tags": ["string"],
                "detected_issues": ["string"],
                "should_end": "boolean",
                "should_end_reason": "string|null",
                "expected_answer_hint": "string|null",
                "micro_feedback": "string|null",
            },
            "rules": [
                "Chỉ trả về một JSON object hợp lệ.",
                "Mỗi lượt chỉ hỏi một câu chính.",
                "Giữ phong cách tiếng Việt chuyên nghiệp, có thể chèn thuật ngữ tiếng Anh khi cần.",
                "Không hỏi chủ đề nhạy cảm bị cấm.",
            ],
            "context": context,
        }

        import json

        return [
            {"role": "system", "content": f"{system_prompt}\n\nHuong dan theo vai tro:\n{role_prompt}"},
            {"role": "user", "content": json.dumps(instructions, ensure_ascii=False)},
        ]

    def build_evaluator_messages(self, context: Dict[str, Any]) -> List[Dict[str, str]]:
        session = context.get("session", {})
        role = session.get("role", "")
        language = session.get("language", "vi")
        system_prompt = self.load_system_evaluator_prompt(language=language)
        rubric = self.load_rubric(role=role, level=session.get("level", "junior"))

        payload = {
            "required_schema": {
                "overall_score": "int(0-100)",
                "dimension_scores": {"dimension": "int(0-100)"},
                "strengths": ["string"],
                "weaknesses": ["string"],
                "red_flags": ["string"],
                "improvement_plan": ["string"],
                "sample_better_answers": ["string"],
                "final_summary": "string",
            },
            "rubric": rubric,
            "context": context,
            "rules": [
                "Chỉ trả về một JSON object hợp lệ.",
                "Chấm điểm dựa trên bằng chứng, không cho điểm cao khi thiếu dẫn chứng.",
            ],
        }

        import json

        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ]
