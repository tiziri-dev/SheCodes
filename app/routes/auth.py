"""Connexion et consultation du compte connecté."""

import logging
import os

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.utilisateur import Utilisateur
from app.security import create_token, get_current_user, require_role, verify_password


router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger("shecodes.auth")


@router.post("/login")
def login(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    email = form_data.username.strip().lower()
    user = db.scalar(select(Utilisateur).where(Utilisateur.email == email))
    if user is None or not user.actif or not verify_password(
        form_data.password, user.mot_de_passe_hash
    ):
        logger.warning("login_failed")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_token(user)
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=os.getenv("APP_ENV", "development").lower() == "production",
        samesite="lax",
        max_age=int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")) * 60,
    )
    logger.info("login_success user_id=%s", user.id)
    return {"access_token": token, "token_type": "bearer", "role": user.role}


@router.get("/me")
def me(user: Utilisateur = Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "role": user.role,
            "nom": user.nom, "prenom": user.prenom}


@router.get("/admin-check")
def admin_check(_user: Utilisateur = Depends(require_role("admin"))):
    return {"status": "allowed"}


@router.get("/logout")
def logout(response: Response):
    response.delete_cookie("access_token", samesite="lax")
    return {"status": "logged_out"}