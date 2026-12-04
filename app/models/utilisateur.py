"""Un seul compte par personne ; le rôle détermine les droits d'accès."""

from sqlalchemy import Boolean, CheckConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

ROLES = (
    "etudiant",
    "enseignant",
    "scolarite",
    "responsable_departement",
    "admin",
)

class Utilisateur(Base):
    __tablename__ = "utilisateurs"
    __table_args__ = (
        CheckConstraint(
            "role IN ('etudiant', 'enseignant', 'scolarite', "
            "'responsable_departement', 'admin')",
            name="ck_utilisateurs_role",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(100), nullable=False)
    prenom: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    mot_de_passe_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    actif: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)