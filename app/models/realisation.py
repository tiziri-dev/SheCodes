"""Historique des seances effectivement realisees."""

from datetime import date, datetime, time

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class RealisationSeance(Base):
    __tablename__ = "realisations_seances"
    __table_args__ = (
        CheckConstraint("duree_secondes > 0", name="ck_realisation_duree_positive"),
        CheckConstraint("heure_fin > heure_debut", name="ck_realisation_horaire"),
        CheckConstraint(
            "type_cible IN ('groupe', 'section') AND cible_id > 0",
            name="ck_realisation_cible",
        ),
        UniqueConstraint(
            "promotion_id", "module_id", "type_cible", "cible_id",
            "date_seance", "heure_debut", "heure_fin",
            name="uq_realisation_occurrence",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Conserver la preuve historique meme si la seance source est supprimee.
    seance_id: Mapped[int | None] = mapped_column(
        ForeignKey("seances.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )
    promotion_id: Mapped[int] = mapped_column(
        ForeignKey("promotions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    module_id: Mapped[int] = mapped_column(
        ForeignKey("modules.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    # Identite de la cible au moment de la confirmation (groupe ou section).
    # Elle reste independante des copies de seance entre versions.
    type_cible: Mapped[str] = mapped_column(String(10), nullable=False)
    cible_id: Mapped[int] = mapped_column(Integer, nullable=False)
    date_seance: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    heure_debut: Mapped[time] = mapped_column(Time, nullable=False)
    heure_fin: Mapped[time] = mapped_column(Time, nullable=False)
    duree_secondes: Mapped[int] = mapped_column(Integer, nullable=False)
    confirmateur_id: Mapped[int | None] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="SET NULL"),
        nullable=True,
    )
    date_confirmation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False,
    )
