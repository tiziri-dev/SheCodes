import os
from app.database import SessionLocal
from app.models.utilisateur import Utilisateur, Admin
from app.security import hash_password
from app.models.enums import RoleUtilisateur


def creer_utilisateurs_demo():
    db = SessionLocal()
    try:
        # Vérifier si l'admin existe déjà (idempotent)
        if db.query(Utilisateur).filter(Utilisateur.email == "admin@univ-bejaia.dz").first():
            print("L'admin existe déjà.")
            return

        # Mot de passe depuis l'environnement (E14 : pas de mot de passe faible en dur)
        password = os.getenv("DEMO_USER_PASSWORD")
        if not password or len(password) < 12:
            raise SystemExit(
                "DEMO_USER_PASSWORD manquant ou trop court (>= 12 caracteres)"
            )

        admin = Admin(
            email="admin@univ-bejaia.dz",
            mot_de_passe_hash=hash_password(password),
            nom="Admin",
            prenom="Super",
            matricule="ADM001",
            role=RoleUtilisateur.admin,
        )
        db.add(admin)
        db.commit()
        print("Admin admin@univ-bejaia.dz cree (mot de passe via DEMO_USER_PASSWORD)")
    finally:
        db.close()


if __name__ == "__main__":
    creer_utilisateurs_demo()