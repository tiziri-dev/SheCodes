"""Schemas Pydantic pour les versions d'emploi du temps SheCodes."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import StatutVersion
from app.schemas.referentiels import EntierPositif, IdentifiantPositif


class VersionBase(BaseModel):
    """Options communes pour les echanges API."""

    model_config = ConfigDict(
        from_attributes=True,
        str_strip_whitespace=True,
        extra="forbid",
    )


class VersionCreate(VersionBase):
    """Creation d'un brouillon vide ou copie d'une version existante."""

    promotion_id: IdentifiantPositif
    version_source_id: IdentifiantPositif | None = None
    libelle: str | None = Field(default=None, max_length=150)

    @field_validator("libelle", mode="before")
    @classmethod
    def normaliser_libelle(cls, valeur):
        if isinstance(valeur, str):
            valeur = valeur.strip()
            if "\x00" in valeur:
                raise ValueError("Le libelle contient un caractere interdit.")
            return valeur or None
        return valeur


class VersionRead(VersionBase):
    """Donnees d'une version renvoyees au frontend."""

    id: IdentifiantPositif
    promotion_id: IdentifiantPositif
    createur_id: IdentifiantPositif | None = None
    numero_version: EntierPositif
    libelle: str | None = None
    statut: StatutVersion
    date_creation: datetime
    date_publication: datetime | None = None
