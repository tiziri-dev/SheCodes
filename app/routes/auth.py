from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session
import logging
import os
import secrets

from app.database import get_db
from app.limite_connexion import effacer_echecs, noter_echec, secondes_restantes
from app.models.utilisateur import Utilisateur
from app.security import (
    HACHAGE_FACTICE, create_token, get_current_user, require_role, verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger("shecodes.auth")

IS_PROD = os.getenv("APP_ENV", "development") == "production"


class Token(BaseModel):
    access_token: str
    token_type: str
    role: str
    csrf_token: str


class UtilisateurProfil(BaseModel):
    id: int
    matricule: str
    nom: str
    prenom: str
    email: EmailStr
    role: str
    actif: bool
    groupe_nom: str | None = None
    enseignant_nom: str | None = None

    model_config = {"from_attributes": True}


@router.post("/login", response_model=Token)
def login(
    request: Request,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    email = form_data.username.strip().lower()
    ip = request.client.host if request.client else "inconnue"

    attente = secondes_restantes(ip, email)
    if attente:
        logger.warning("login_blocked ip=%s", ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Trop d'essais. Reessayez dans quelques minutes.",
            headers={"Retry-After": str(attente)},
        )

    user = db.scalar(select(Utilisateur).where(Utilisateur.email == email))
    mot_de_passe_valide = verify_password(
        form_data.password, user.mot_de_passe_hash if user else HACHAGE_FACTICE
    )

    if user is None or not user.actif or not mot_de_passe_valide:
        noter_echec(ip, email)
        # Ni l'email ni le mot de passe ne sont ecrits dans les logs.
        logger.warning("login_failed ip=%s", ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect",
            headers={"WWW-Authenticate": "Bearer"},
        )

    effacer_echecs(ip, email)
    role_value = user.role.value if hasattr(user.role, "value") else str(user.role)
    access_token = create_token({"sub": str(user.id), "role": role_value})
    csrf_token = secrets.token_urlsafe(32)

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=IS_PROD,
        samesite="strict",
        max_age=60 * 60,
        path="/",
    )
    response.set_cookie(
        key="csrf_token",
        value=csrf_token,
        httponly=False,
        secure=IS_PROD,
        samesite="strict",
        max_age=60 * 60,
        path="/",
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "role": role_value,
        "csrf_token": csrf_token,
    }


@router.get("/me", response_model=UtilisateurProfil)
def read_users_me(current_user: Utilisateur = Depends(get_current_user)):
    role_value = (
        current_user.role.value
        if hasattr(current_user.role, "value")
        else str(current_user.role)
    )

    groupe_nom = None
    enseignant_nom = None

    if role_value == "etudiant" and getattr(current_user, "groupe", None):
        groupe_nom = current_user.groupe.code

    if role_value == "enseignant":
        enseignant_nom = f"{current_user.prenom} {current_user.nom}"

    return {
        "id": current_user.id,
        "matricule": current_user.matricule,
        "nom": current_user.nom,
        "prenom": current_user.prenom,
        "email": current_user.email,
        "role": role_value,
        "actif": current_user.actif,
        "groupe_nom": groupe_nom,
        "enseignant_nom": enseignant_nom,
    }


@router.get("/admin-check")
def admin_check(_user: Utilisateur = Depends(require_role("admin"))):
    return {"status": "allowed"}


@router.get("/logout")
def logout(response: Response):
    response.delete_cookie(
        key="access_token",
        path="/",
        secure=IS_PROD,
        samesite="strict",
        httponly=True,
    )
    response.delete_cookie(
        key="csrf_token",
        path="/",
        secure=IS_PROD,
        samesite="strict",
        httponly=False,
    )
    return {"status": "logged_out"}