import os
from app.database import SessionLocal
from app.models.enums import RoleUtilisateur
from app.models.utilisateur import (
    Admin,
    Enseignant,
    Etudiant,
    Scolarite,
    ResponsableDepartement,
    Utilisateur,
)
from app.security import hash_password


def _get_password() -> str:
    password = os.getenv("DEMO_USER_PASSWORD")
    if not password or len(password) < 12:
        raise SystemExit(
            "DEMO_USER_PASSWORD manquant ou trop court (>= 12 caracteres)"
        )
    return password


def creer_utilisateurs_demo():
    db = SessionLocal()
    try:
        password = _get_password()
        hash_pw = hash_password(password)

        def existe(email: str) -> bool:
            return (
                db.query(Utilisateur).filter(Utilisateur.email == email).first()
                is not None
            )

        # --- Administrateur ---
        if not existe("admin@univ-bejaia.dz"):
            db.add(
                Admin(
                    matricule="ADM001",
                    nom="Admin",
                    prenom="Super",
                    email="admin@univ-bejaia.dz",
                    mot_de_passe_hash=hash_pw,
                    role=RoleUtilisateur.admin,
                    niveau_acces="total",
                )
            )
            print("Admin cree : admin@univ-bejaia.dz")

        # --- Scolarite (Administration) ---
        if not existe("scolarite@univ-bejaia.dz"):
            db.add(
                Scolarite(
                    matricule="SCO001",
                    nom="Scolarite",
                    prenom="Service",
                    email="scolarite@univ-bejaia.dz",
                    mot_de_passe_hash=hash_pw,
                    role=RoleUtilisateur.scolarite,
                    service="Scolarite Departement Informatique",
                )
            )
            print("Scolarite cree : scolarite@univ-bejaia.dz")

        # --- Responsable departement ---
        if not existe("responsable@univ-bejaia.dz"):
            db.add(
                ResponsableDepartement(
                    matricule="RES001",
                    nom="Responsable",
                    prenom="Dept",
                    email="responsable@univ-bejaia.dz",
                    mot_de_passe_hash=hash_pw,
                    role=RoleUtilisateur.responsable_departement,
                    departement="Informatique",
                )
            )
            print("Responsable cree : responsable@univ-bejaia.dz")

        # --- Enseignant ---
        if not existe("enseignant@univ-bejaia.dz"):
            db.add(
                Enseignant(
                    matricule="ENS001",
                    nom="Benamara",
                    prenom="Nassim",
                    email="enseignant@univ-bejaia.dz",
                    mot_de_passe_hash=hash_pw,
                    role=RoleUtilisateur.enseignant,
                    grade="Maitre de conferences",
                    specialite="Informatique",
                    charge_horaire_max=12.0,
                )
            )
            print("Enseignant cree : enseignant@univ-bejaia.dz")

        # --- Etudiant ---
        if not existe("etudiant@univ-bejaia.dz"):
            db.add(
                Etudiant(
                    matricule="ETU001",
                    nom="Etudiant",
                    prenom="Test",
                    email="etudiant@univ-bejaia.dz",
                    mot_de_passe_hash=hash_pw,
                    role=RoleUtilisateur.etudiant,
                    groupe_id=None,  # sera rattache quand un groupe existera
                )
            )
            print("Etudiant cree : etudiant@univ-bejaia.dz")

        db.commit()
        print("Seed utilisateurs termine.")
    finally:
        db.close()


if __name__ == "__main__":
    creer_utilisateurs_demo()