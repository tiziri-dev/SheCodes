"""Schemas Pydantic pour confirmer et consulter les seances realisees."""

from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.schemas.referentiels import IdentifiantPositif


class RealisationCreate(BaseModel):
    """Duree effective declaree lors de la confirmation d'une seance."""

    model_config = ConfigDict(extra="forbid")

    duree_minutes: int = Field(strict=True, gt=0, le=1440)


class RealisationRead(BaseModel):
    """Preuve de realisation renvoyee par le backend."""

    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: IdentifiantPositif
    seance_id: IdentifiantPositif | None
    promotion_id: IdentifiantPositif
    module_id: IdentifiantPositif
    type_cible: Literal["groupe", "section"]
    cible_id: IdentifiantPositif
    date_seance: date
    heure_debut: time
    heure_fin: time
    duree_secondes: int = Field(gt=0)
    confirmateur_id: IdentifiantPositif | None
    date_confirmation: datetime

    @computed_field
    @property
    def duree_minutes(self) -> float:
        return self.duree_secondes / 60
