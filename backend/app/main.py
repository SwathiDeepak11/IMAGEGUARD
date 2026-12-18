"""IMAGEGUARD AI - FastAPI application entry point.

Run (from the backend folder):  uvicorn app.main:app --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import config
from .database import SessionLocal, init_db
from .routes import api_router
from .services import demo_generator, repository
from .services.validation import ImageValidationError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("imageguard")


def _prepare_demos() -> None:
    try:
        demo_generator.generate_all()
    except Exception:
        log.exception("Could not pre-generate the demonstration images")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()  # creates folders and tables on first launch
    db = SessionLocal()
    try:
        stale = repository.mark_stale_processing(db)
        if stale:
            log.warning("Marked %d interrupted investigation(s) as failed", stale)
    finally:
        db.close()
    threading.Thread(target=_prepare_demos, name="demo-generator", daemon=True).start()
    log.info("%s %s ready", config.APP_NAME, config.APP_VERSION)
    yield


app = FastAPI(
    title=config.APP_NAME,
    description=config.APP_TAGLINE,
    version=config.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(ImageValidationError)
async def validation_error_handler(request: Request, exc: ImageValidationError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message, "code": exc.code})


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    log.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "An internal error occurred.", "code": "internal_error"})


app.include_router(api_router)

# Optional: serve the production build of the React app (npm run build) from the same port.
_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if (_DIST / "index.html").exists():
    from fastapi.staticfiles import StaticFiles

    app.mount("/", StaticFiles(directory=str(_DIST), html=True), name="frontend")
