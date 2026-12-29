from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import StatutSeance, StatutVersion, TypeSeance

if TYPE_CHECKING:
    from app.models.notification import Notification


class VersionEmploiDuTemps(Base):
    __tablename__ = "versions_emploi_du_temps"
    __table_args__ = (
        CheckConstraint("numero_version > 0", name="ck_version_edt_numero_positif"),
        UniqueConstraint("promotion_id", "numero_version", name="uq_version_promotion_numero"),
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
