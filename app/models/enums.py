# app/models/enums.py
import enum


class RoleUtilisateur(str, enum.Enum):
    etudiant = "etudiant"
    enseignant = "enseignant"
    scolarite = "scolarite"
    responsable_departement = "responsable_departement"
    admin = "admin"


class Cycle(str, enum.Enum):
    ingenieur = "ingenieur"
    lmd = "lmd"


class TypeSalle(str, enum.Enum):
    amphi = "amphi"
    td = "td"
    tp = "tp"
    laboratoire = "laboratoire"


class TypeSeance(str, enum.Enum):
    cours = "cours"
    td = "td"
    tp = "tp"
    rattrapage = "rattrapage"


class StatutSeance(str, enum.Enum):
    validee = "validee"
    reportee = "reportee"
    annulee = "annulee"


class StatutVersion(str, enum.Enum):
    brouillon = "brouillon"
    en_validation = "en_validation"
    publiee = "publiee"
    archivee = "archivee"


class TypeEvenement(str, enum.Enum):
    changement_salle = "changement_salle"
    changement_horaire = "changement_horaire"
    annulation = "annulation"
    rattrapage = "rattrapage"
    publication = "publication"