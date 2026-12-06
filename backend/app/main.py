"""AssetPulse AI - FastAPI application entry point."""
import logging
import os
import time
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import BASE_DIR, DEFAULT_JWT_SECRET, settings
from app.database import get_db, init_indexes
from app.routers import ai, analytics, assets, auth, data, maintenance, ml, reports, users
from app.services import ml_service, seed_service
from app.utils.logging_config import setup_logging

setup_logging()
log = logging.getLogger("assetpulse")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not settings.is_mock_db and settings.JWT_SECRET == DEFAULT_JWT_SECRET:
        raise RuntimeError("Refusing to start: set a strong JWT_SECRET environment variable when using a real database.")
    init_indexes()
    ml_service.ensure_models()
    seed_service.bootstrap(get_db())
    log.info("%s %s started (db=%s)", settings.APP_NAME, settings.APP_VERSION, "in-memory" if settings.is_mock_db else "MongoDB")
    yield


app = FastAPI(title="AssetPulse AI API", version=settings.APP_VERSION, lifespan=lifespan,
              description="Predictive maintenance & asset management: assets, sensor data, ETL, ML predictions, AI assistant, reports.")

app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def access_log(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    if request.url.path != "/api/health":
        log.info("%s %s -> %s (%.0f ms)", request.method, request.url.path, response.status_code, (time.time() - start) * 1000)
    return response


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/api/health", tags=["System"])
def health():
    try:
        get_db().command("ping") if not settings.is_mock_db else None
        db_ok = True
    except Exception:
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "database": "up" if db_ok else "down",
            "version": settings.APP_VERSION, "models_loaded": ml_service.bundle._loaded}


for r in (auth, users, assets, maintenance, analytics, ml, ai, data, reports):
    app.include_router(r.router)

# Optional: serve the built React app from the same process (single-container / no-nginx setups).
# Set FRONTEND_DIST to frontend/dist. In Docker Compose nginx serves the frontend instead.
_dist = Path(os.getenv("FRONTEND_DIST", BASE_DIR.parent / "frontend" / "dist"))
if _dist.is_dir() and (_dist / "index.html").exists():
    app.mount("/static", StaticFiles(directory=_dist / "static"), name="static-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        candidate = (_dist / full_path).resolve()
        if full_path and candidate.is_file() and _dist.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(_dist / "index.html")
