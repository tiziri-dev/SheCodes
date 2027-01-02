
"""Schemas Pydantic des referentiels de SheCodes."""

import json
from datetime import time
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import Cycle, TypeSalle


IdentifiantPositif = Annotated[int, Field(gt=0, le=2147483647, strict=True)]
EntierPositif = Annotated[int, Field(gt=0, le=2147483647, strict=True)]
NombrePositifOuNul = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Texte50 = Annotated[str, Field(min_length=1, max_length=50)]
JourSemaine = Literal[
    "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"
]


class ReferentielBase(BaseModel):
    """Options communes aux donnees entrantes et sortantes."""

    model_config = ConfigDict(
        from_attributes=True,
        str_strip_whitespace=True,
        extra="forbid",
    )


class PromotionCreate(ReferentielBase):
    code: Texte50
    cycle: Cycle
    filiere: str = Field(min_length=1, max_length=120)
    niveau: Texte50
    annee_universitaire: str = Field(min_length=1, max_length=20)


class PromotionUpdate(PromotionCreate):
    """Modification complete (PUT)."""


class PromotionRead(PromotionCreate):
    id: IdentifiantPositif


class SectionCreate(ReferentielBase):
    promotion_id: IdentifiantPositif
    code: Texte50
    effectif: EntierPositif


class SectionUpdate(SectionCreate):
    """Modification complete (PUT)."""


class SectionRead(SectionCreate):
    id: IdentifiantPositif


class GroupeCreate(ReferentielBase):
    section_id: IdentifiantPositif
    code: Texte50
    effectif: EntierPositif


class GroupeUpdate(GroupeCreate):
    """Modification complete (PUT)."""


class GroupeRead(GroupeCreate):
    id: IdentifiantPositif


class SalleCreate(ReferentielBase):
    numero: Texte50
    bloc: Texte50
    type_salle: TypeSalle
    capacite: EntierPositif
    equipements: dict | list | None = None

    @field_validator("equipements")
    @classmethod
    def verifier_equipements(cls, valeur):
        if valeur is not None:
            try:
                json.dumps(valeur, allow_nan=False)
            except (ValueError, TypeError) as exc:
                raise ValueError("Equipements JSON invalides.") from exc
        return valeur


class SalleUpdate(SalleCreate):
    """Modification complete (PUT)."""


class SalleRead(SalleCreate):
    id: IdentifiantPositif


class CreneauCreate(ReferentielBase):
    jour_semaine: JourSemaine
    heure_debut: time
    heure_fin: time

    @field_validator("jour_semaine", mode="before")
    @classmethod
    def normaliser_jour(cls, valeur):
        return valeur.strip().lower() if isinstance(valeur, str) else valeur

    @field_validator("heure_debut", "heure_fin")
    @classmethod
    def verifier_heure_locale(cls, valeur):
        if valeur.tzinfo is not None:
            raise ValueError("Utiliser une heure locale sans fuseau horaire.")
        return valeur

    @model_validator(mode="after")
    def verifier_horaires(self):
        if self.heure_fin <= self.heure_debut:
            raise ValueError("L'heure de fin doit etre apres l'heure de debut.")
        return self


class CreneauUpdate(CreneauCreate):
    """Modification complete (PUT)."""


class CreneauRead(CreneauCreate):
    id: IdentifiantPositif


class ModuleCreate(ReferentielBase):
    code: Texte50
    intitule: str = Field(min_length=1, max_length=200)
    semestre: str = Field(min_length=1, max_length=20)
    volume_horaire_prevu: NombrePositifOuNul
    type_salle_requis: TypeSalle
    equipements_requis: dict | list | None = None

    @field_validator("equipements_requis")
    @classmethod
    def verifier_equipements(cls, valeur):
        if valeur is not None:
            try:
                json.dumps(valeur, allow_nan=False)
            except (ValueError, TypeError) as exc:
                raise ValueError("Equipements JSON invalides.") from exc
        return valeur


class ModuleUpdate(ModuleCreate):
    """Modification complete (PUT)."""


class ModuleRead(ModuleCreate):
    id: IdentifiantPositif


class EtudiantCreate(ReferentielBase):
    """Donnees d'un etudiant, sans role ni mot de passe."""

    matricule: Texte50
    nom: str = Field(min_length=1, max_length=100)
    prenom: str = Field(min_length=1, max_length=100)
    email: str = Field(
        min_length=1,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    groupe_id: IdentifiantPositif | None = None

    @field_validator("email")
    @classmethod
    def normaliser_email(cls, valeur):
        return valeur.lower()


class EtudiantUpdate(EtudiantCreate):
    """Modification complete des donnees d'un etudiant."""


class EtudiantRead(ReferentielBase):
    """Donnees d'un etudiant exposees par l'API."""

    id: IdentifiantPositif
    matricule: Texte50
    nom: str
    prenom: str
    email: str
    groupe_id: IdentifiantPositif | None = None


class EnseignantCreate(ReferentielBase):
    """Donnees de referentiel, sans mot de passe ni role fourni par le client."""

    matricule: Texte50
    nom: str = Field(min_length=1, max_length=100)
    prenom: str = Field(min_length=1, max_length=100)
    email: str = Field(
        min_length=1,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    grade: str | None = Field(default=None, max_length=100)
    specialite: str | None = Field(default=None, max_length=150)
    charge_horaire_max: NombrePositifOuNul | None = None

    @field_validator("email")
    @classmethod
    def normaliser_email(cls, valeur):
        return valeur.lower()


class EnseignantUpdate(EnseignantCreate):
    """Modification complete des donnees de referentiel (PUT)."""

class EnseignantRead(ReferentielBase):
    """Donnees completes d'un enseignant exposees par l'API."""

    id: IdentifiantPositif
    matricule: Texte50
    nom: str
    prenom: str
    email: str
    grade: str | None = None
    specialite: str | None = None
    charge_horaire_max: NombrePositifOuNul | None = None


class ErreurImport(ReferentielBase):
    ligne: EntierPositif
    message: str


class ResultatImport(ReferentielBase):
    importes: int = Field(ge=0)
    erreurs: list[ErreurImport]
