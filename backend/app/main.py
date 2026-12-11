from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="OpenSource Compass")
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@app.get("/api/health")
async def health():
    return {"status": "ok"}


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
