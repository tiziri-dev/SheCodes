"""Créer un compte de démonstration sans mot de passe stocké dans le dépôt.

Depuis la racine du dépôt : python -m scripts.init_demo_user
"""

from getpass import getpass

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models.utilisateur import ROLES, Utilisateur
from app.security import hash_password


def main() -> None:
    Base.metadata.create_all(bind=engine)
    email = input("Email : ").strip().lower()
    nom = input("Nom : ").strip()
    prenom = input("Prenom : ").strip()
    role = input(f"Role {ROLES} [admin] : ").strip() or "admin"
    if not email or not nom or not prenom or role not in ROLES:
        raise SystemExit("Informations invalides")
    password = getpass("Mot de passe (12 caracteres minimum) : ")
    if len(password) < 12:
        raise SystemExit("Mot de passe trop court")
    with SessionLocal() as db:
        if db.scalar(select(Utilisateur).where(Utilisateur.email == email)):
            raise SystemExit("Ce compte existe deja")
        db.add(Utilisateur(
            email=email, nom=nom, prenom=prenom, role=role,
            mot_de_passe_hash=hash_password(password), actif=True,
        ))
        db.commit()
    print("Compte de demonstration cree")


if __name__ == "__main__":
    main()