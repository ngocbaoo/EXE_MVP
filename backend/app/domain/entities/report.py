from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any

@dataclass
class Report:
    id: str
    session_id: str
    overall_score: int
    full_report_json: Dict[str, Any]
    created_at: datetime = field(default_factory=datetime.utcnow)
