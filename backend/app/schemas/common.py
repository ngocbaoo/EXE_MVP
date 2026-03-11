from typing import Any, Dict, Optional
from pydantic import BaseModel

class ErrorResponse(BaseModel):
    status: str = "error"
    error_code: str
    message: str
    details: Optional[Dict[str, Any]] = None
