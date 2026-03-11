from fastapi import APIRouter, File, UploadFile, Form, Depends
from app.schemas.cv import CVUploadResponse
from app.core.dependencies import get_upload_cv_use_case
from app.application.usecases.upload_cv import UploadCVUseCase
from typing import Optional

router = APIRouter()

@router.post("/upload", response_model=CVUploadResponse)
async def upload_cv(
    session_id: str = Form(...), 
    file: UploadFile = File(...),
    cv_text: Optional[str] = Form(None),
    use_case: UploadCVUseCase = Depends(get_upload_cv_use_case)
):
    content = await file.read()
    
    cv_profile = use_case.execute(
        session_id=session_id,
        file_bytes=content,
        file_name=file.filename or "cv_upload",
        manual_text=cv_text,
    )
    return CVUploadResponse(cv_profile=cv_profile)
