from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session
import os

from app.database import get_db
from app.models.utilisateur import Utilisateur
from app.security import create_token, get_current_user, require_role, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


class Token(BaseModel):
    access_token: str
    token_type: str
    role: str


class UtilisateurProfil(BaseModel):
    id: int
    matricule: str
    nom: str
    prenom: str
    email: EmailStr
    role: str
    actif: bool

    model_config = {"from_attributes": True}


@router.post("/login", response_model=Token)
def login(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    email = form_data.username.strip().lower()
    user = db.scalar(select(Utilisateur).where(Utilisateur.email == email))

    if (
        user is None
        or not user.actif
        or not verify_password(form_data.password, user.mot_de_passe_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect",
            headers={"WWW-Authenticate": "Bearer"},
        )

    role_value = user.role.value if hasattr(user.role, "value") else str(user.role)
    access_token = create_token({"sub": str(user.id), "role": role_value})

    # Ajout du cookie HttpOnly (sécurité)
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        max_age=60 * 60,  # 1 heure
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "role": role_value,
    }


@router.get("/me", response_model=UtilisateurProfil)
def read_users_me(current_user: Utilisateur = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "matricule": current_user.matricule,
        "nom": current_user.nom,
        "prenom": current_user.prenom,
        "email": current_user.email,
        "role": (
            current_user.role.value
            if hasattr(current_user.role, "value")
            else str(current_user.role)
        ),
        "actif": current_user.actif,
    }


@router.get("/admin-check")
def admin_check(_user: Utilisateur = Depends(require_role("admin"))):
    return {"status": "allowed"}


@router.get("/logout")
def logout(response: Response):
    response.delete_cookie(key="access_token", samesite="lax")
    return {"status": "logged_out"}