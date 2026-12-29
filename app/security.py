"""Hachage des mots de passe, jetons JWT et contrôle des rôles."""

from datetime import datetime, timedelta, timezone
import os

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.enums import RoleUtilisateur
from app.models.utilisateur import Utilisateur

ALGORITHM = "HS256"
password_context = CryptContext(schemes=["pbkdf2_sha256", "bcrypt"], deprecated="auto")
bearer = HTTPBearer(auto_error=False)

ALLOWED_ROLES: tuple[str, ...] = tuple(role.value for role in RoleUtilisateur)


def _get_secret_key() -> str:
    try:
        from app.config import settings  # type: ignore

        secret = getattr(settings, "SECRET_KEY", None) or os.getenv("JWT_SECRET", "")
    except Exception:
        secret = os.getenv("JWT_SECRET", "") or os.getenv("SECRET_KEY", "")
    return secret or ""


def _get_expire_minutes() -> int:
    try:
        from config import settings  # type: ignore

        val = getattr(settings, "ACCESS_TOKEN_EXPIRE_MINUTES", None)
        if val is not None:
            return int(val)
    except Exception:
        pass
    return int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))


def jwt_secret() -> str:
    secret = _get_secret_key()
    if len(secret) < 32 or secret in {
        "change_me",
        "change_me_in_production",
        "change-me-in-production",
    }:
        raise RuntimeError(
            "Le secret JWT doit contenir au moins 32 caracteres aleatoires"
        )
    return secret


def hash_password(password: str) -> str:
    return password_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_context.verify(password, password_hash)


def create_token(subject_or_user: Utilisateur | dict | str) -> str:
    """Crée un JWT à partir d'un objet Utilisateur, d'un dict ou d'un identifiant."""
    minutes = _get_expire_minutes()
    now = datetime.now(timezone.utc)

    if isinstance(subject_or_user, Utilisateur):
        role_value = (
            subject_or_user.role.value
            if hasattr(subject_or_user.role, "value")
            else str(subject_or_user.role)
        )
        payload: dict = {
            "sub": str(subject_or_user.id),
            "role": role_value,
            "iat": now,
            "exp": now + timedelta(minutes=minutes),
        }
    elif isinstance(subject_or_user, dict):
        payload = {
            **subject_or_user,
            "iat": now,
            "exp": now + timedelta(minutes=minutes),
        }
    else:
        payload = {
            "sub": str(subject_or_user),
            "iat": now,
            "exp": now + timedelta(minutes=minutes),
        }

    return jwt.encode(payload, jwt_secret(), algorithm=ALGORITHM)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Utilisateur:
    token = (
        credentials.credentials
        if credentials
        else request.cookies.get("access_token")
    )
    error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentification requise ou jeton invalide",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise error

    try:
        payload = jwt.decode(token, jwt_secret(), algorithms=[ALGORITHM])
        sub = payload.get("sub")
        if sub is None:
            raise error
        user_id = int(sub)
    except (JWTError, KeyError, TypeError, ValueError):
        raise error from None

    user = db.get(Utilisateur, user_id)
    if user is None or not user.actif:
        raise error

    role_value = user.role.value if hasattr(user.role, "value") else str(user.role)
    if role_value not in ALLOWED_ROLES:
        raise error

    return user


def require_role(*allowed_roles: str | RoleUtilisateur):
    normalized_roles = [
        r.value if isinstance(r, RoleUtilisateur) else str(r) for r in allowed_roles
    ]
    unknown = set(normalized_roles) - set(ALLOWED_ROLES)
    if unknown:
        raise ValueError(f"Roles inconnus : {sorted(unknown)}")

    def check(user: Utilisateur = Depends(get_current_user)) -> Utilisateur:
        role_value = user.role.value if hasattr(user.role, "value") else str(user.role)
        if role_value not in normalized_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acces refuse pour ce role",
            )
        return user

    return check