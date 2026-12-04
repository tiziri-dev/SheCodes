from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.enums import StatutSeance, StatutVersion, TypeEvenement, TypeSeance
from app.models.utilisateurs import Base


class VersionEmploiDuTemps(Base):
    __tablename__ = "versions_emploi_du_temps"
    __table_args__ = (
        CheckConstraint("numero_version > 0", name="ck_version_edt_numero_positif"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    promotion_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("promotions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    createur_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("utilisateurs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    numero_version: Mapped[int] = mapped_column(Integer, nullable=False)
    libelle: Mapped[str | None] = mapped_column(String(150), nullable=True)
    statut: Mapped[StatutVersion] = mapped_column(
        Enum(
            StatutVersion,
            name="statut_version",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        default=StatutVersion.brouillon,
        nullable=False,
        index=True,
    )
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    date_publication: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    seances: Mapped[list["Seance"]] = relationship(
        "Seance",
        back_populates="version",
        cascade="all, delete-orphan",
    )


class Seance(Base):
    __tablename__ = "seances"
    __table_args__ = (
        CheckConstraint(
            "(section_id IS NOT NULL) OR (groupe_id IS NOT NULL)",
            name="ck_seance_cible_section_ou_groupe",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    version_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("versions_emploi_du_temps.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    module_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("modules.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    enseignant_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("enseignants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    salle_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("salles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    creneau_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("creneaux.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    section_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("sections.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    groupe_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("groupes.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    date_seance: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    type_seance: Mapped[TypeSeance] = mapped_column(
        Enum(
            TypeSeance,
            name="type_seance",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        index=True,
    )
    statut: Mapped[StatutSeance] = mapped_column(
        Enum(
            StatutSeance,
            name="statut_seance",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        default=StatutSeance.validee,
        nullable=False,
        index=True,
    )
    remarque: Mapped[str | None] = mapped_column(Text, nullable=True)

    version: Mapped["VersionEmploiDuTemps"] = relationship(
        "VersionEmploiDuTemps",
        back_populates="seances",
    )
    notifications: Mapped[list["Notification"]] = relationship(
        "Notification",
        back_populates="seance",
    )


class Indisponibilite(Base):
    __tablename__ = "indisponibilites"
    __table_args__ = (
        CheckConstraint("date_fin >= date_debut", name="ck_indisponibilite_dates_coherentes"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    enseignant_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("enseignants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    date_debut: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    date_fin: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    motif: Mapped[str | None] = mapped_column(String(255), nullable=True)
    validee: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    destinataire_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("utilisateurs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    seance_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("seances.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    type_evenement: Mapped[TypeEvenement] = mapped_column(
        Enum(
            TypeEvenement,
            name="type_evenement",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        index=True,
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    lue: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    date_envoi: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    seance: Mapped["Seance | None"] = relationship("Seance", back_populates="notifications")