"""Charge tous les modèles SQLAlchemy du projet SheCodes."""

from app.models.enums import (
    Cycle,
    RoleUtilisateur,
    StatutSeance,
    StatutVersion,
    TypeEvenement,
    TypeSalle,
    TypeSeance,
)
from app.models.utilisateur import (
    Admin,
    Enseignant,
    Etudiant,
    ResponsableDepartement,
    Scolarite,
    Utilisateur,
)
from app.models.referentiels import (
    Creneau,
    Groupe,
    Module,
    Promotion,
    Salle,
    Section,
)
from app.models.planning import Seance, VersionEmploiDuTemps
from app.models.indisponibilite import Indisponibilite
from app.models.notification import Notification
from app.models.realisation import RealisationSeance

__all__ = [
    "Admin",
    "Creneau",
    "Cycle",
    "Enseignant",
    "Etudiant",
    "Groupe",
    "Indisponibilite",
    "Module",
    "Notification",
    "Promotion",
    "RealisationSeance",
    "ResponsableDepartement",
    "RoleUtilisateur",
    "Salle",
    "Scolarite",
    "Seance",
    "Section",
    "StatutSeance",
    "StatutVersion",
    "TypeEvenement",
    "TypeSalle",
    "TypeSeance",
    "Utilisateur",
    "VersionEmploiDuTemps",
]
