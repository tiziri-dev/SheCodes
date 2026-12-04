from getpass import getpass
from sqlalchemy import select
from app.database import Base, SessionLocal, engine

# 1. On force le chargement de TOUS les modèles d'Alyssa

from app.models.referentiels import Groupe
from app.models.enums import RoleUtilisateur
from app.models.utilisateur import Utilisateur
from app.security import hash_password

ROLES = tuple(role.value for role in RoleUtilisateur)

def main():
    print("Création des tables...")
    # 2. On crée les tables
    Base.metadata.create_all(bind=engine)
    print("Tables creees !")

    matricule = input("Matricule : ").strip()
    email = input("Email : ").strip().lower()
    nom = input("Nom : ").strip()
    prenom = input("Prenom : ").strip()
    role = input(f"Role {ROLES} [admin] : ").strip().lower() or "admin"

    if not matricule or not email or not nom or not prenom or role not in ROLES:
        raise SystemExit("Informations invalides")

    password = getpass("Mot de passe (12 caracteres minimum) : ")
    if len(password) < 12:
        raise SystemExit("Mot de passe trop court")

    with SessionLocal() as db:
        # On vérifie si l'utilisateur existe déjà
        existing = db.scalar(select(Utilisateur).where(Utilisateur.email == email))
        if existing:
            raise SystemExit("Ce compte existe deja")

        db.add(
            Utilisateur(
                matricule=matricule,
                email=email,
                nom=nom,
                prenom=prenom,
                role=RoleUtilisateur(role),
                mot_de_passe_hash=hash_password(password),
                actif=True,
            )
        )
        db.commit()

    print("✅ Compte de demonstration cree avec succes !")

if __name__ == "__main__":
    main()