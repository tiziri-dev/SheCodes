from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import TypeEvenement

if TYPE_CHECKING:
    from app.models.planning import Seance
    from app.models.utilisateur import Utilisateur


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

    destinataire: Mapped["Utilisateur"] = relationship("Utilisateur")
    seance: Mapped["Seance | None"] = relationship(
        "Seance",
        back_populates="notifications",
    )
