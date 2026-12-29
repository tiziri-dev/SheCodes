from app.database import SessionLocal
from app.models.utilisateurs import Utilisateur, Admin
from app.security import hash_password
from app.models.enums import RoleUtilisateur

def creer_utilisateurs_demo():
    db = SessionLocal()
    try:
        # Vérifier si l'admin existe déjà
        if db.query(Utilisateur).filter(Utilisateur.email == "admin@univ-bejaia.dz").first():
            print("L'admin existe déjà.")
            return

        # Créer un admin
        admin = Admin(
            email="admin@univ-bejaia.dz",
            mot_de_passe_hash=hash_password("admin123"),
            nom="Admin",
            prenom="Super",
            matricule="ADM001",
            role=RoleUtilisateur.admin
        )
        db.add(admin)
        db.commit()
        print("✅ Utilisateur admin@univ-bejaia.dz créé (mot de passe: admin123)")
    finally:
        db.close()

if __name__ == "__main__":
    creer_utilisateurs_demo()