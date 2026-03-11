from pydantic import BaseModel
from typing import Any, Dict

class FinalReport(BaseModel):
    overall_score: int
    full_report_json: Dict[str, Any]
