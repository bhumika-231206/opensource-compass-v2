from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .auth import router as auth_router, verify_mutation
from .production import validate_production
from .database import SessionLocal, get_session
from .notes import router as notes_router
from .discovery import router as discovery_router
from .workspace import router as workspace_router
from .assistant import router as intelligence_router

@asynccontextmanager
async def lifespan(application):
    validate_production()
    yield


app = FastAPI(title="OpenSource Compass", lifespan=lifespan)
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


app.include_router(auth_router)
app.include_router(notes_router)
app.include_router(discovery_router)
app.include_router(workspace_router)
app.include_router(intelligence_router)


@app.middleware("http")
async def auth_headers(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.method not in {"GET", "HEAD", "OPTIONS"}:
        try:
            with SessionLocal() as db:
                verify_mutation(request, db)
        except HTTPException as error:
            response = JSONResponse({"detail": error.detail}, status_code=error.status_code)
        else:
            response = await call_next(request)
    else:
        response = await call_next(request)
    if request.url.path.startswith(("/api/auth/", "/api/notes", "/api/workspace")):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/ready")
async def ready(session: Session = Depends(get_session)):
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database unavailable") from None
    return {"status": "ready"}


@app.get("/api/info")
async def info():
    return {
        "name": "OpenSource Compass",
        "tagline": "Discover smarter. Contribute confidently.",
        "version": "0.1.0",
    }


@app.get("/")
async def index():
    if not (DIST / "index.html").is_file():
        raise HTTPException(status_code=503, detail="Frontend build missing. Run npm run build.")
    return FileResponse(DIST / "index.html")


if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")
