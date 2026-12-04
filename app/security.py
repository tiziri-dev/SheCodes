"""Hachage des mots de passe, jetons JWT et contrôle des rôles."""

import os
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.utilisateur import ROLES, Utilisateur


ALGORITHM = "HS256"
password_context = CryptContext(schemes=["pbkdf2_sha256", "bcrypt"], deprecated="auto")
bearer = HTTPBearer(auto_error=False)


def jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET", "")
    if len(secret) < 32 or secret in {"change_me", "change_me_in_production"}:
        raise RuntimeError("JWT_SECRET doit contenir au moins 32 caracteres aleatoires")
    return secret


def hash_password(password: str) -> str:
    return password_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_context.verify(password, password_hash)


def create_token(user: Utilisateur) -> str:
    minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user.id), "iat": now, "exp": now + timedelta(minutes=minutes)},
        jwt_secret(),
        algorithm=ALGORITHM,
    )


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Utilisateur:
    token = credentials.credentials if credentials else request.cookies.get("access_token")
    error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentification requise ou jeton invalide",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise error
    try:
        payload = jwt.decode(token, jwt_secret(), algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (JWTError, KeyError, TypeError, ValueError):
        raise error from None
    user = db.get(Utilisateur, user_id)
    if user is None or not user.actif or user.role not in ROLES:
        raise error
    return user


def require_role(*allowed_roles: str):
    unknown = set(allowed_roles) - set(ROLES)
    if unknown:
        raise ValueError(f"Roles inconnus : {sorted(unknown)}")

    def check(user: Utilisateur = Depends(get_current_user)) -> Utilisateur:
        if user.role not in allowed_roles:
            raise HTTPException(status_code=403, detail="Acces refuse pour ce role")
        return user

    return check