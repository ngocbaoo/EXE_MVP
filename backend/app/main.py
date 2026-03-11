from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.api import routes_session, routes_cv, routes_stt, routes_interview, routes_tts, routes_avatar, routes_realtime
from app.db.database import init_db
from app.schemas.common import ErrorResponse

app = FastAPI(title="AI Interview MVP API", version="0.1.0")


def _error_payload(
    *,
    error_code: str,
    message: str,
    details: dict | None = None,
) -> dict:
    return ErrorResponse(
        error_code=error_code,
        message=message,
        details=details,
    ).model_dump()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes_session.router, prefix="/api/session", tags=["session"])
app.include_router(routes_cv.router, prefix="/api/cv", tags=["cv"])
app.include_router(routes_stt.router, prefix="/api/stt", tags=["stt"])
app.include_router(routes_interview.router, prefix="/api/interview", tags=["interview"])
app.include_router(routes_tts.router, prefix="/api/tts", tags=["tts"])
app.include_router(routes_avatar.router, prefix="/api/avatar", tags=["avatar"])
app.include_router(routes_realtime.router, prefix="/api/realtime", tags=["realtime"])


@app.on_event("startup")
def startup_event():
    init_db()


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Request, exc: HTTPException):
    message = str(exc.detail) if exc.detail else "Yeu cau that bai"
    payload = _error_payload(
        error_code=f"HTTP_{exc.status_code}",
        message=message,
        details={"detail": exc.detail},
    )
    return JSONResponse(status_code=exc.status_code, content=payload)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError):
    payload = _error_payload(
        error_code="VALIDATION_ERROR",
        message="Du lieu gui len khong hop le",
        details={"errors": exc.errors()},
    )
    return JSONResponse(status_code=422, content=payload)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_: Request, exc: Exception):
    payload = _error_payload(
        error_code="INTERNAL_SERVER_ERROR",
        message="He thong gap loi khong mong muon",
        details={"type": exc.__class__.__name__},
    )
    return JSONResponse(status_code=500, content=payload)


@app.get("/health")
def health_check():
    return {"status": "ok"}
