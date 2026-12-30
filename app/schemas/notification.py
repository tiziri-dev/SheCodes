"""Schema Pydantic des notifications de SheCodes."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import TypeEvenement
from app.schemas.referentiels import IdentifiantPositif


class NotificationRead(BaseModel):
    """Notification renvoyee au destinataire authentifie."""

    model_config = ConfigDict(
        from_attributes=True,
        str_strip_whitespace=True,
        extra="forbid",
    )

    id: IdentifiantPositif
    seance_id: IdentifiantPositif | None = None
    type_evenement: TypeEvenement
    message: str = Field(min_length=1)
    lue: bool
    date_envoi: datetime

    # Le destinataire_id reste gere par le backend.
    # Les notifications sont generees par le service metier.
    # PATCH /notifications/{id}/lue ne necessite aucun corps JSON.
