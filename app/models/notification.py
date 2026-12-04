from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.enums import TypeEvenement
from app.models.utilisateur import Base


class Notification(Base):
    __tablename__ = "notification"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    utilisateur_id: Mapped[int] = mapped_column(
        ForeignKey("utilisateur.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type_evenement: Mapped[TypeEvenement] = mapped_column(
        Enum(TypeEvenement, name="type_evenement", native_enum=False),
        nullable=False,
        index=True,
    )
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    est_lue: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    date_envoi: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    utilisateur = relationship("Utilisateur", back_populates="notifications")