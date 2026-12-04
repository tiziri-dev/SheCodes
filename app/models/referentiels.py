from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Enum,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.enums import Cycle, TypeSalle
from app.models.utilisateur import Base

if TYPE_CHECKING:
    from app.models.indisponibilite import Indisponibilite
    from app.models.utilisateur import Etudiant

class Promotion(Base):
    __tablename__ = "promotion"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    cycle: Mapped[Cycle] = mapped_column(
        Enum(
            Cycle,
            name="cycle",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
    )
    filiere: Mapped[str] = mapped_column(String(120), nullable=False)
    niveau: Mapped[str] = mapped_column(String(50), nullable=False)
    annee_universitaire: Mapped[str] = mapped_column(String(20), nullable=False)

    sections: Mapped[list["Section"]] = relationship(
        "Section",
        back_populates="promotion",
        cascade="all, delete-orphan",
    )


class Section(Base):
    __tablename__ = "section"
    __table_args__ = (
        UniqueConstraint("promotion_id", "code", name="uq_section_promotion_code"),
        CheckConstraint("effectif > 0", name="ck_section_effectif_positif"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    promotion_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("promotion.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    effectif: Mapped[int] = mapped_column(Integer, nullable=False)

    promotion: Mapped["Promotion"] = relationship("Promotion", back_populates="sections")
    groupes: Mapped[list["Groupe"]] = relationship(
        "Groupe",
        back_populates="section",
        cascade="all, delete-orphan",
    )


class Groupe(Base):
    __tablename__ = "groupe"
    __table_args__ = (
        UniqueConstraint("section_id", "code", name="uq_groupe_section_code"),
        CheckConstraint("effectif > 0", name="ck_groupe_effectif_positif"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    section_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("section.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    effectif: Mapped[int] = mapped_column(Integer, nullable=False)

    section: Mapped["Section"] = relationship("Section", back_populates="groupes")
    etudiants: Mapped[list["Etudiant"]] = relationship("Etudiant", back_populates="groupe")


class Salle(Base):
    __tablename__ = "salle"
    __table_args__ = (
        UniqueConstraint("numero", "bloc", name="uq_salle_numero_bloc"),
        CheckConstraint("capacite > 0", name="ck_salle_capacite_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    numero: Mapped[str] = mapped_column(String(50), nullable=False)
    bloc: Mapped[str] = mapped_column(String(50), nullable=False)
    type_salle: Mapped[TypeSalle] = mapped_column(
        Enum(
            TypeSalle,
            name="type_salle",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        index=True,
    )
    capacite: Mapped[int] = mapped_column(Integer, nullable=False)
    equipements: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)


class Creneau(Base):
    __tablename__ = "creneau"
    __table_args__ = (
        UniqueConstraint("jour_semaine", "heure_debut", "heure_fin", name="uq_creneau_jour_horaire"),
        CheckConstraint("heure_fin > heure_debut", name="ck_creneau_heure_fin_apres_debut"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    jour_semaine: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    heure_debut: Mapped[object] = mapped_column(Time, nullable=False)
    heure_fin: Mapped[object] = mapped_column(Time, nullable=False)

    indisponibilites: Mapped[list["Indisponibilite"]] = relationship(
        "Indisponibilite",
        back_populates="creneau",
    )


class Module(Base):
    __tablename__ = "module"
    __table_args__ = (
        CheckConstraint("volume_horaire_prevu >= 0", name="ck_module_volume_horaire_positif"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    intitule: Mapped[str] = mapped_column(String(200), nullable=False)
    semestre: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    volume_horaire_prevu: Mapped[float] = mapped_column(Float, nullable=False)
    type_salle_requis: Mapped[TypeSalle] = mapped_column(
        Enum(
            TypeSalle,
            name="type_salle",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
    )
    equipements_requis: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)