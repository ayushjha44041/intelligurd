from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1 import analysis, audit, auth, sources, users, videos
from app.core.config import get_settings
from app.database.session import get_db

settings = get_settings()
docs = settings.environment != "production"

# No CORS middleware: the SPA and API share an origin (Vite proxy in dev, Nginx in prod).
app = FastAPI(
    title="IntelliGuard AI API",
    version="0.2.0",
    docs_url="/api/docs" if docs else None,
    redoc_url=None,
    openapi_url="/api/openapi.json" if docs else None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://intelligurd-c96u.vercel.app",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth.router, prefix="/api/v1")
for module in (users, sources, videos, analysis, audit):
    app.include_router(module.router, prefix="/api/v1")


@app.exception_handler(RequestValidationError)
def validation_error(_: Request, exc: RequestValidationError):
    """FastAPI's default echoes the input back, which would include passwords."""
    errors = [{"field": str(e["loc"][-1]), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse({"detail": errors}, status_code=422)


@app.middleware("http")
async def no_store(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/api/health", tags=["health"])
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.get("/")
def root():
    return {"status": "ok", "service": "IntelliGuard AI API", "docs": "/docs"}
