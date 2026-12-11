from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .database import get_session

app = FastAPI(title="OpenSource Compass")
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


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
