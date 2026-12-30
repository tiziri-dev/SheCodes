"""Schemas Pydantic pour la planification des seances de SheCodes."""

from datetime import date, time

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import StatutSeance, TypeSeance
from app.schemas.referentiels import EntierPositif, IdentifiantPositif


class SchemaSeance(BaseModel):
    """Options communes de validation et de lecture SQLAlchemy."""

    model_config = ConfigDict(
        from_attributes=True,
        str_strip_whitespace=True,
        extra="forbid",
    )


class SeanceBase(SchemaSeance):
    module_id: IdentifiantPositif
    enseignant_id: IdentifiantPositif
    salle_id: IdentifiantPositif
    creneau_id: IdentifiantPositif
    groupe_id: IdentifiantPositif | None = None
    section_id: IdentifiantPositif | None = None
    date_seance: date
    type_seance: TypeSeance
    remarque: str | None = None

    @model_validator(mode="after")
    def verifier_cible(self):
        if self.groupe_id is None and self.section_id is None:
            raise ValueError("Une seance doit concerner un groupe ou une section.")
        # Si les deux sont fournis, leur coherence sera verifiee en base
        # par le service verifier_conflits.
        return self


class SeanceCreate(SeanceBase):
    """Creation et verification des conflits avant planification."""

    version_id: IdentifiantPositif


class SeanceUpdate(SeanceBase):
    """Modification complete (PUT), sans changer la version existante."""

    statut: StatutSeance


class SeancePatch(SchemaSeance):
    """Modification partielle (PATCH), notamment le glisser-deposer."""

    module_id: IdentifiantPositif | None = None
    enseignant_id: IdentifiantPositif | None = None
    salle_id: IdentifiantPositif | None = None
    creneau_id: IdentifiantPositif | None = None
    groupe_id: IdentifiantPositif | None = None
    section_id: IdentifiantPositif | None = None
    date_seance: date | None = None
    type_seance: TypeSeance | None = None
    statut: StatutSeance | None = None
    remarque: str | None = None

    @model_validator(mode="after")
    def verifier_modification(self):
        champs = self.model_fields_set
        if not champs:
            raise ValueError("Au moins un champ doit etre modifie.")

        # Un champ absent reste inchange ; null explicite est interdit
        # pour les champs obligatoires d'une seance planifiee.
        for champ in (
            "module_id", "enseignant_id", "salle_id", "creneau_id",
            "date_seance", "type_seance", "statut",
        ):
            if champ in champs and getattr(self, champ) is None:
                raise ValueError(f"Le champ {champ} ne peut pas etre nul.")

        if {"groupe_id", "section_id"}.issubset(champs):
            if self.groupe_id is None and self.section_id is None:
                raise ValueError("Une seance doit conserver une cible.")

        # La route doit fusionner ces champs avec la seance existante
        # puis revalider la cible et les conflits dans la transaction.
        return self


class SeanceRead(SchemaSeance):
    """Seance renvoyee au frontend, avec les libelles d'affichage."""

    id: IdentifiantPositif
    version_id: IdentifiantPositif
    module_id: IdentifiantPositif
    enseignant_id: IdentifiantPositif | None
    salle_id: IdentifiantPositif | None
    creneau_id: IdentifiantPositif | None
    groupe_id: IdentifiantPositif | None
    section_id: IdentifiantPositif | None
    date_seance: date
    type_seance: TypeSeance
    statut: StatutSeance
    remarque: str | None = None

    # Les routes enrichiront ces champs depuis les referentiels.
    module_nom: str | None = None
    enseignant_nom: str | None = None
    groupe_nom: str | None = None
    section_nom: str | None = None
    salle_nom: str | None = None


class ConflitsRead(SchemaSeance):
    """Format de retour du service verifier_conflits."""

    conflits: list[str]


class CreneauDisponibleRead(SchemaSeance):
    """Suggestion renvoyee par le service suggerer_creneaux_libres."""

    date_seance: date
    creneau_id: IdentifiantPositif
    heure_debut: time
    heure_fin: time
    salle_id: IdentifiantPositif
    numero: str = Field(min_length=1, max_length=50)
    bloc: str = Field(min_length=1, max_length=50)
    capacite: EntierPositif
