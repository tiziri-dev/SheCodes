from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum, Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import RoleUtilisateur

if TYPE_CHECKING:
    from app.models.referentiels import Groupe


class Utilisateur(Base):
    __tablename__ = "utilisateurs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    matricule: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    nom: Mapped[str] = mapped_column(String(100), nullable=False)
    prenom: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    mot_de_passe_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[RoleUtilisateur] = mapped_column(
        Enum(
            RoleUtilisateur,
            name="role_utilisateur",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        index=True,
    )
    actif: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __mapper_args__ = {
        "polymorphic_identity": "utilisateur",
        "polymorphic_on": role,
    }


class Etudiant(Utilisateur):
    __tablename__ = "etudiants"

    id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("utilisateurs.id", ondelete="CASCADE"),
        primary_key=True,
    )
    groupe_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("groupes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    groupe: Mapped["Groupe | None"] = relationship("Groupe", back_populates="etudiants")

    __mapper_args__ = {
        "polymorphic_identity": RoleUtilisateur.etudiant.value,
    }


class Enseignant(Utilisateur):
    __tablename__ = "enseignants"

    id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("utilisateurs.id", ondelete="CASCADE"),
        primary_key=True,
    )
    grade: Mapped[str | None] = mapped_column(String(100), nullable=True)
    specialite: Mapped[str | None] = mapped_column(String(150), nullable=True)
    charge_horaire_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    voeux: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)

    __mapper_args__ = {
        "polymorphic_identity": RoleUtilisateur.enseignant.value,
    }


class Scolarite(Utilisateur):
    __tablename__ = "scolarites"

    id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("utilisateurs.id", ondelete="CASCADE"),
        primary_key=True,
    )
    service: Mapped[str | None] = mapped_column(String(150), nullable=True)

    __mapper_args__ = {
        "polymorphic_identity": RoleUtilisateur.scolarite.value,
    }


class ResponsableDepartement(Utilisateur):
    __tablename__ = "responsables_departement"

    id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("utilisateurs.id", ondelete="CASCADE"),
        primary_key=True,
    )
    departement: Mapped[str | None] = mapped_column(String(150), nullable=True)

    __mapper_args__ = {
        "polymorphic_identity": RoleUtilisateur.responsable_departement.value,
    }


class Admin(Utilisateur):
    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("utilisateurs.id", ondelete="CASCADE"),
        primary_key=True,
    )
    niveau_acces: Mapped[str | None] = mapped_column(String(100), nullable=True)

    __mapper_args__ = {
        "polymorphic_identity": RoleUtilisateur.admin.value,
    }
