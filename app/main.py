"""Application FastAPI : pages, santé, observabilité et authentification."""

import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv  # <-- Import ajouté ici
load_dotenv()                   # <-- CETTE LIGNE MANQUAIT ! Elle charge le fichier .env

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

# Importe tous les modèles pour enregistrer toutes les tables sur Base.metadata
import app.models  # noqa: F401
from app.database import get_db
from app.models.utilisateur import Utilisateur
from app.observability import configure_logging, count_request, snapshot_counts
from app.security import get_current_user, jwt_secret, require_role
from app.routes.auth import router as auth_router


configure_logging()
logger = logging.getLogger("shecodes.http")
TEMPLATES = Path(__file__).parent / "templates"
START_TIME = time.monotonic()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    jwt_secret()  # Refuser le démarrage si le secret est absent ou faible.
    yield


app = FastAPI(title="SheCodes EDT", lifespan=lifespan)
app.include_router(auth_router)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    started = time.monotonic()
    try:
        response = await call_next(request)
        status_code = response.status_code
    except Exception:
        count_request(500)
        logger.exception(
            "request_failed method=%s path=%s",
            request.method,
            request.url.path,
        )
        raise
    count_request(status_code)
    logger.info(
        "request method=%s path=%s status=%s duration_ms=%.1f",
        request.method,
        request.url.path,
        status_code,
        (time.monotonic() - started) * 1000,
    )
    return response


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/login")


@app.get("/login", include_in_schema=False)
def login_page():
    return FileResponse(TEMPLATES / "login.html")


@app.get("/dashboard", include_in_schema=False)
def dashboard(_user: Utilisateur = Depends(get_current_user)):
    return FileResponse(TEMPLATES / "dashboard.html")


@app.get("/health", tags=["observability"])
def health():
    """Liveness : le serveur HTTP répond. Ne teste pas PostgreSQL."""
    return {"status": "ok"}


@app.get("/ready", tags=["observability"])
def ready(db: Session = Depends(get_db)):
    """Readiness : la base répond à une requête simple."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("database_unavailable")
        raise HTTPException(status_code=503, detail="Base indisponible") from None
    return {"status": "ok", "database": "ok"}


@app.get("/metrics", tags=["observability"])
def metrics(_user: Utilisateur = Depends(require_role("admin"))):
    """Indicateur simple pour la démo ; accès réservé à l'admin."""
    return {
        "uptime_seconds": round(time.monotonic() - START_TIME, 1),
        "http_requests_by_status": snapshot_counts(),
    }