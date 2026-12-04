from datetime import date
from typing import Optional

from sqlalchemy import Date, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.utilisateur import Base


class Indisponibilite(Base):
    __tablename__ = "indisponibilite"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    enseignant_id: Mapped[int] = mapped_column(
        ForeignKey("enseignant.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    creneau_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("creneau.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    date_debut: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    date_fin: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    motif: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    enseignant = relationship("Enseignant", back_populates="indisponibilites")
    creneau = relationship("Creneau", back_populates="indisponibilites")