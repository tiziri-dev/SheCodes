"""Schemas Pydantic des indisponibilites et voeux des enseignants."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, RootModel, field_validator, model_validator

from app.schemas.referentiels import IdentifiantPositif, NombrePositifOuNul


class IndisponibiliteBase(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        str_strip_whitespace=True,
        extra="forbid",
    )


class IndisponibiliteCreate(IndisponibiliteBase):
    """Declaration d'une indisponibilite par l'enseignant connecte."""

    creneau_id: IdentifiantPositif | None = None
    date_debut: date
    date_fin: date
    motif: str | None = None

    @field_validator("motif")
    @classmethod
    def verifier_motif(cls, valeur):
        if valeur is not None and "\x00" in valeur:
            raise ValueError("Le motif contient un caractere interdit.")
        return valeur or None

    @model_validator(mode="after")
    def verifier_dates(self):
        if self.date_fin < self.date_debut:
            raise ValueError("La date de fin doit etre egale ou posterieure a la date de debut.")
        return self


class IndisponibiliteUpdate(IndisponibiliteCreate):
    """Element du tableau PUT : id existant ou nouvelle declaration."""

    id: IdentifiantPositif | None = None


class IndisponibilitesUpdate(RootModel[list[IndisponibiliteUpdate]]):
    """Tableau complet envoye par le profil enseignant."""

    @model_validator(mode="after")
    def verifier_doublons(self):
        ids = set()
        declarations = set()
        for indisponibilite in self.root:
            identifiant = indisponibilite.id
            if identifiant is not None:
                if identifiant in ids:
                    raise ValueError("Une indisponibilite ne peut apparaitre deux fois.")
                ids.add(identifiant)

            cle = (
                indisponibilite.creneau_id,
                indisponibilite.date_debut,
                indisponibilite.date_fin,
            )
            if cle in declarations:
                raise ValueError("Deux declarations ne peuvent avoir les memes dates et creneau.")
            declarations.add(cle)

        # La route devra verifier que chaque id appartient a l'enseignant
        # connecte, puis enregistrer le tableau dans une seule transaction.
        return self


class IndisponibiliteRead(IndisponibiliteCreate):
    """Declaration renvoyee au profil ou a la scolarite autorisee."""

    id: IdentifiantPositif
    enseignant_id: IdentifiantPositif
    validee: bool
    enseignant_nom: str | None = None


class VoeuUpdate(IndisponibiliteBase):
    """Preference horaire envoyee par le profil enseignant."""

    voeu: Literal["matin", "apresmidi", "aucun"]


class VoeuRead(VoeuUpdate):
    """Preference et charge horaire maximale affichees au profil."""

    charge_horaire_max: NombrePositifOuNul | None = None
