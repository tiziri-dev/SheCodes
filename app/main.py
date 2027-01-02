"""Application FastAPI : pages, santé, observabilité et authentification."""

import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.database import Base, engine, get_db
from app.models.utilisateur import Utilisateur
from app.observability import configure_logging, count_request, snapshot_counts
from app.security import get_current_user, jwt_secret, require_role
from app.routes.auth import router as auth_router
from app.routes import creer_routeur_metier

configure_logging()
logger = logging.getLogger("shecodes.http")
TEMPLATES = Path(__file__).parent / "templates"
START_TIME = time.monotonic()
# 'unsafe-inline' reste necessaire : les pages contiennent leur JavaScript.
CSP = "; ".join((
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com",
    "img-src 'self' data:",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    jwt_secret()
    if not os.getenv("TESTING"):
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="SheCodes EDT", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(creer_routeur_metier())


# Starlette execute en premier le dernier middleware declare :
# en-tetes, puis journal, puis CSRF. Un refus CSRF est donc journalise.
@app.middleware("http")
async def csrf_protection(request: Request, call_next):
    if request.url.path.startswith("/auth/"):
        return await call_next(request)

    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        if "access_token" in request.cookies and "authorization" not in request.headers:
            csrf_cookie = request.cookies.get("csrf_token")
            csrf_header = request.headers.get("X-CSRF-Token")
            if not csrf_cookie or not csrf_header or csrf_cookie != csrf_header:
                # Une HTTPException levee dans un middleware devient une erreur 500.
                return JSONResponse(
                    status_code=403, content={"detail": "CSRF token invalide"}
                )
    return await call_next(request)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    started = time.monotonic()
    try:
        response = await call_next(request)
        status_code = response.status_code
    except Exception:
        count_request(500)
        logger.exception("request_failed method=%s path=%s", request.method, request.url.path)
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


@app.middleware("http")
async def en_tetes_securite(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    # Swagger charge ses fichiers depuis un CDN : pas de CSP sur /docs.
    if not request.url.path.startswith(("/docs", "/redoc")):
        response.headers["Content-Security-Policy"] = CSP
    if os.getenv("APP_ENV") == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/login")


@app.get("/login", include_in_schema=False)
def login_page():
    return FileResponse(TEMPLATES / "login.html")


@app.get("/dashboard", include_in_schema=False)
def dashboard(user: Utilisateur = Depends(get_current_user)):
    role_value = user.role.value if hasattr(user.role, "value") else str(user.role)
    if role_value in ("etudiant", "enseignant"):
        return RedirectResponse("/edt", status_code=302)
    return FileResponse(TEMPLATES / "dashboard.html")


@app.get("/edt", include_in_schema=False)
def edt(_user: Utilisateur = Depends(get_current_user)):
    return FileResponse(TEMPLATES / "edt.html")


@app.get("/import", include_in_schema=False)
def import_csv(_user: Utilisateur = Depends(get_current_user)):
    return FileResponse(TEMPLATES / "import.html")


@app.get("/profil", include_in_schema=False)
def profil(_user: Utilisateur = Depends(get_current_user)):
    return FileResponse(TEMPLATES / "profil_enseignant.html")


@app.get("/parametres", include_in_schema=False)
def parametres(_user: Utilisateur = Depends(get_current_user)):
    return FileResponse(TEMPLATES / "parametres.html")


@app.get("/health", tags=["observability"])
def health():
    return {"status": "ok"}


@app.get("/ready", tags=["observability"])
def ready(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("database_unavailable")
        raise HTTPException(status_code=503, detail="Base indisponible") from None
    return {"status": "ok", "database": "ok"}


@app.get("/metrics", tags=["observability"])
def metrics(_user: Utilisateur = Depends(require_role("admin"))):
    return {
        "uptime_seconds": round(time.monotonic() - START_TIME, 1),
        "http_requests_by_status": snapshot_counts(),
    }