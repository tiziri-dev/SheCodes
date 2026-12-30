from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.referentiels import Creneau
    from app.models.utilisateur import Enseignant


class Indisponibilite(Base):
    __tablename__ = "indisponibilites"
    __table_args__ = (
        CheckConstraint(
            "date_fin >= date_debut",
            name="ck_indisponibilite_dates_coherentes",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    enseignant_id: Mapped[int] = mapped_column(
        ForeignKey("enseignants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    creneau_id: Mapped[int | None] = mapped_column(
        ForeignKey("creneaux.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    date_debut: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    date_fin: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    motif: Mapped[str | None] = mapped_column(Text, nullable=True)
    validee: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    enseignant: Mapped["Enseignant"] = relationship("Enseignant")
    creneau: Mapped["Creneau | None"] = relationship("Creneau")
