"""Confirmation des seances effectuees, independamment des versions d'EDT."""

from datetime import datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Creneau,
    Promotion,
    RealisationSeance,
    RoleUtilisateur,
    Seance,
    StatutSeance,
    StatutVersion,
    Utilisateur,
    VersionEmploiDuTemps,
)
from app.services.conflits import JOURS

# Les dates et heures des creneaux sont celles du departement de Bejaia.
# UTC+1, sans dependance supplementaire aux donnees de fuseaux de Docker.
FUSEAU_DEPARTEMENT = timezone(timedelta(hours=1))


class RealisationIntrouvable(ValueError):
    """La seance ou sa version est inexistante."""


class RealisationInvalide(ValueError):
    """La seance n'est pas eligible a une confirmation."""


class ConflitRealisation(ValueError):
    """Une confirmation incompatible existe deja."""


class RealisationInterdite(PermissionError):
    """L'utilisateur ne peut pas confirmer une seance."""


def _obtenir_occurrence(db: Session, seance: Seance, version: VersionEmploiDuTemps):
    """Identifie une occurrence, meme lorsque son id change entre versions."""
    creneau = db.get(Creneau, seance.creneau_id) if seance.creneau_id else None
    if (
        creneau is None
        or creneau.heure_fin <= creneau.heure_debut
        or creneau.jour_semaine.strip().lower() != JOURS[seance.date_seance.weekday()]
    ):
        raise RealisationInvalide("La seance ne possede pas de creneau valide.")

    if seance.groupe_id is not None:
        type_cible, cible_id = "groupe", seance.groupe_id
    elif seance.section_id is not None:
        type_cible, cible_id = "section", seance.section_id
    else:
        raise RealisationInvalide("La seance ne possede pas de cible.")

    return {
        "promotion_id": version.promotion_id,
        "module_id": seance.module_id,
        "type_cible": type_cible,
        "cible_id": cible_id,
        "date_seance": seance.date_seance,
        "heure_debut": creneau.heure_debut,
        "heure_fin": creneau.heure_fin,
    }


def _chercher_realisation(db: Session, seance_id: int, occurrence: dict):
    # Premier controle : confirmation de cette seance exacte.
    realisation = db.scalar(
        select(RealisationSeance).where(RealisationSeance.seance_id == seance_id)
    )
    if realisation is not None:
        return realisation

    # Second controle : meme occurrence deja confirmee dans une autre version.
    return db.scalar(select(RealisationSeance).filter_by(**occurrence))


def obtenir_realisation(db: Session, seance_id: int) -> RealisationSeance | None:
    """Retrouve la confirmation d'une seance ou de sa copie dans un EDT."""
    seance = db.get(Seance, seance_id)
    if seance is None:
        raise RealisationIntrouvable("Seance introuvable.")

    realisation = db.scalar(
        select(RealisationSeance).where(RealisationSeance.seance_id == seance_id)
    )
    if realisation is not None:
        return realisation

    version = db.get(VersionEmploiDuTemps, seance.version_id)
    if version is None:
        raise RealisationIntrouvable("Version introuvable.")

    try:
        occurrence = _obtenir_occurrence(db, seance, version)
    except RealisationInvalide:
        # Une seance incomplete ne peut pas avoir de confirmation par occurrence.
        return None
    return _chercher_realisation(db, seance.id, occurrence)


def confirmer_realisation(
    db: Session,
    seance_id: int,
    duree_minutes: int,
    confirmateur_id: int,
) -> RealisationSeance:
    """Enregistre une duree effective declaree par la scolarite ou l'admin.

    Le service ne valide ni ne publie de version et ne modifie pas la seance.
    Le commit (ou le rollback) appartient a la route appelante.
    """
    if (
    isinstance(duree_minutes, bool)
    or not isinstance(duree_minutes, int)
    or not 1 <= duree_minutes <= 1440
    ):
        raise RealisationInvalide("La duree doit etre comprise entre 1 et 1440 minutes.")

    db.flush()
    confirmateur = db.get(Utilisateur, confirmateur_id)
    if (
        confirmateur is None
        or not confirmateur.actif
        or confirmateur.role not in (RoleUtilisateur.admin, RoleUtilisateur.scolarite)
    ):
        raise RealisationInterdite("Seuls la scolarite et l'administrateur peuvent confirmer.")

    # Meme ordre de verrouillage que la planification et la publication.
    db.scalars(select(Promotion.id).order_by(Promotion.id).with_for_update()).all()
    version_id = db.scalar(select(Seance.version_id).where(Seance.id == seance_id))
    if version_id is None:
        raise RealisationIntrouvable("Seance introuvable.")

    version = db.scalar(
        select(VersionEmploiDuTemps).where(VersionEmploiDuTemps.id == version_id)
        .with_for_update().execution_options(populate_existing=True)
    )
    if version is None:
        raise RealisationIntrouvable("Version introuvable.")

    seance = db.scalar(
        select(Seance).where(Seance.id == seance_id)
        .with_for_update().execution_options(populate_existing=True)
    )
    if seance is None:
        raise RealisationIntrouvable("Seance introuvable.")

    if version.statut != StatutVersion.publiee:
        raise RealisationInvalide("Seule une seance du planning publie peut etre confirmee.")
    if seance.statut != StatutSeance.validee:
        raise RealisationInvalide("Une seance annulee ou reportee ne peut pas etre confirmee.")
    if seance.enseignant_id is None or seance.salle_id is None:
        raise RealisationInvalide("La seance est incomplete.")

    occurrence = _obtenir_occurrence(db, seance, version)
    debut = datetime.combine(
        seance.date_seance, occurrence["heure_debut"], tzinfo=FUSEAU_DEPARTEMENT,
    )
    fin = datetime.combine(
        seance.date_seance, occurrence["heure_fin"], tzinfo=FUSEAU_DEPARTEMENT,
    )
    maintenant = datetime.now(FUSEAU_DEPARTEMENT)
    if maintenant < fin:
        raise RealisationInvalide("La seance doit etre terminee avant confirmation.")

    # La duree peut differer du creneau prevu, mais doit rester possible
    # depuis le debut planifie et au cours de la meme journee.
    fin_journee = datetime.combine(
        seance.date_seance + timedelta(days=1), time.min, tzinfo=FUSEAU_DEPARTEMENT,
    )
    duree_secondes = duree_minutes * 60
    if duree_secondes > (min(maintenant, fin_journee) - debut).total_seconds():
        raise RealisationInvalide("La duree declaree depasse le temps disponible.")

    existante = _chercher_realisation(db, seance.id, occurrence)
    if existante is not None:
        if existante.duree_secondes != duree_secondes:
            raise ConflitRealisation("Cette occurrence a deja une confirmation differente.")
        # Repetition idempotente : ni nouvelle ligne ni changement de confirmateur.
        return existante

    realisation = RealisationSeance(
        seance_id=seance.id,
        confirmateur_id=confirmateur.id,
        duree_secondes=duree_secondes,
        **occurrence,
    )
    db.add(realisation)
    db.flush()
    return realisation
