import os

from app.database import SessionLocal
from app.models.enums import RoleUtilisateur
from app.models.utilisateur import Admin, Utilisateur
from app.security import hash_password


def creer_utilisateurs_demo():
    db = SessionLocal()
    try:
        if db.query(Utilisateur).filter(Utilisateur.email == "admin@univ-bejaia.dz").first():
            print("L'admin existe déjà.")
            return

        admin_password = os.getenv("SEED_ADMIN_PASSWORD")
        if not admin_password:
            raise RuntimeError(
                "SEED_ADMIN_PASSWORD doit être défini dans l'environnement"
            )

        admin = Admin(
            email="admin@univ-bejaia.dz",
            mot_de_passe_hash=hash_password(admin_password),
            nom="Admin",
            prenom="Super",
            matricule="ADM001",
        )
        db.add(admin)
        db.commit()
        print("✅ Utilisateur admin@univ-bejaia.dz créé")
    finally:
        db.close()


if __name__ == "__main__":
    creer_utilisateurs_demo()