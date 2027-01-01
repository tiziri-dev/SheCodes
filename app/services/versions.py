"""Gestion des versions et de la publication des emplois du temps SheCodes."""

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Promotion,
    Seance,
    StatutSeance,
    StatutVersion,
    TypeEvenement,
    Utilisateur,
    VersionEmploiDuTemps,
)
from app.services.conflits import verifier_conflits
from app.services.notifications import (
    generer_notifications,
    notifier_changements_version,
    obtenir_destinataires_version,
)


class ConflitsVersion(ValueError):
    """Une version contient des séances invalides ou en conflit."""

    def __init__(self, conflits: list[str]):
        self.conflits = conflits
        super().__init__("La version contient des conflits : " + "; ".join(conflits))


def _verrouiller_promotion(db: Session, promotion_id: int) -> None:
    """Sérialise les créations de versions d'une même promotion sous PostgreSQL."""
    identifiant = db.scalar(
        select(Promotion.id)
        .where(Promotion.id == promotion_id)
        .with_for_update()
    )
    if identifiant is None:
        raise ValueError("Promotion inexistante.")


def _obtenir_version(
    db: Session, version_id: int, *, verrouiller: bool = False
) -> VersionEmploiDuTemps:
    requete = select(VersionEmploiDuTemps).where(
        VersionEmploiDuTemps.id == version_id
    )
    if verrouiller:
        requete = requete.with_for_update().execution_options(populate_existing=True)
    version = db.scalar(requete)
    if version is None:
        raise ValueError("Version d'emploi du temps inexistante.")
    return version


def creer_version(
    db: Session,
    promotion_id: int,
    createur_id: int | None = None,
    libelle: str | None = None,
    *,
    version_source_id: int | None = None,
) -> VersionEmploiDuTemps:
    """Crée un brouillon vide ou une copie d'une version de la même promotion."""
    db.flush()
    _verrouiller_promotion(db, promotion_id)

    if createur_id is not None and db.get(Utilisateur, createur_id) is None:
        raise ValueError("Créateur de la version inexistant.")
    if libelle is not None:
        libelle = libelle.strip() or None
        if libelle is not None and len(libelle) > 150:
            raise ValueError("Le libellé ne peut pas dépasser 150 caractères.")

    source = None
    if version_source_id is not None:
        source = _obtenir_version(db, version_source_id)
        if source.promotion_id != promotion_id:
            raise ValueError("La version source appartient à une autre promotion.")

    dernier_numero = db.scalar(
        select(func.max(VersionEmploiDuTemps.numero_version)).where(
            VersionEmploiDuTemps.promotion_id == promotion_id
        )
    )
    version = VersionEmploiDuTemps(
        promotion_id=promotion_id,
        createur_id=createur_id,
        numero_version=(dernier_numero or 0) + 1,
        libelle=libelle,
        statut=StatutVersion.brouillon,
    )
    db.add(version)
    db.flush()

    if source is not None:
        champs = (
            "module_id", "enseignant_id", "salle_id", "creneau_id",
            "section_id", "groupe_id", "date_seance", "type_seance",
            "statut", "remarque",
        )
        for seance in source.seances:
            donnees = {champ: getattr(seance, champ) for champ in champs}
            db.add(Seance(version_id=version.id, **donnees))
        db.flush()

    return version


def lister_versions(
    db: Session, promotion_id: int | None = None
) -> list[VersionEmploiDuTemps]:
    """Liste les versions, éventuellement limitées à une promotion."""
    requete = select(VersionEmploiDuTemps)
    if promotion_id is not None:
        requete = requete.where(VersionEmploiDuTemps.promotion_id == promotion_id)
    return list(db.scalars(requete.order_by(
        VersionEmploiDuTemps.promotion_id,
        VersionEmploiDuTemps.numero_version.desc(),
    )).all())


def obtenir_version_publiee(
    db: Session, promotion_id: int
) -> VersionEmploiDuTemps | None:
    """Retourne l'unique emploi du temps publié de la promotion."""
    return db.execute(select(VersionEmploiDuTemps).where(
        VersionEmploiDuTemps.promotion_id == promotion_id,
        VersionEmploiDuTemps.statut == StatutVersion.publiee,
    )).scalar_one_or_none()


def verifier_version(db: Session, version_id: int) -> list[str]:
    """Revalide toutes les séances non annulées d'une version."""
    db.flush()
    _obtenir_version(db, version_id)
    seances = db.scalars(select(Seance).where(
        Seance.version_id == version_id,
        Seance.statut != StatutSeance.annulee,
    ).order_by(Seance.id)).all()

    if not seances:
        return ["La version ne contient aucune séance active."]

    conflits = []
    for seance in seances:
        # Une séance provisoire est autorisée en brouillon, pas en publication.
        if (
            seance.enseignant_id is None
            or seance.salle_id is None
            or seance.creneau_id is None
        ):
            conflits.append(
                f"Séance {seance.id} : enseignant, salle ou créneau non affecté."
            )
            continue

        try:
            problemes = verifier_conflits(db, {}, seance_id=seance.id)
        except ValueError as erreur:
            problemes = [str(erreur)]

        conflits.extend(
            f"Séance {seance.id} : {probleme}" for probleme in problemes
        )

    return conflits


def valider_version(db: Session, version_id: int) -> VersionEmploiDuTemps:
    """Approbation d'un brouillon par le responsable de département.

    La charte ne distingue pas les états 'soumise' et 'approuvée' :
    ici en_validation représente la version contrôlée et prête à publier.
    Le rôle de l'appelant devra être vérifié par la route API.
    """
    db.flush()
    version = _obtenir_version(db, version_id, verrouiller=True)
    if version.statut != StatutVersion.brouillon:
        raise ValueError("Seul un brouillon peut être validé.")

    conflits = verifier_version(db, version_id)
    if conflits:
        raise ConflitsVersion(conflits)

    version.statut = StatutVersion.en_validation
    db.flush()
    return version


def rouvrir_version(db: Session, version_id: int) -> VersionEmploiDuTemps:
    """Rend une version validée modifiable; elle devra être validée à nouveau."""
    db.flush()
    version = _obtenir_version(db, version_id, verrouiller=True)
    if version.statut != StatutVersion.en_validation:
        raise ValueError("Seule une version en validation peut être rouverte.")

    version.statut = StatutVersion.brouillon
    db.flush()
    return version


def publier_version(db: Session, version_id: int) -> VersionEmploiDuTemps:
    """Publie une version validée, archive la précédente et crée les notifications.

    Archivage, publication et notifications sont dans la même transaction.
    Le service appelant reste responsable du commit ou du rollback.
    """
    db.flush()

    # Les salles et les enseignants sont partagés entre promotions.
    # Sérialiser les publications concurrentes sous PostgreSQL, dans
    # un ordre constant, avant de recontrôler les emplois du temps.
    db.scalars(select(Promotion.id).order_by(Promotion.id).with_for_update()).all()
    version = _obtenir_version(db, version_id, verrouiller=True)

    if version.statut == StatutVersion.publiee:
        # Une répétition de la requête ne génère pas de notifications en double.
        return version
    if version.statut != StatutVersion.en_validation:
        raise ValueError("La version doit être validée avant sa publication.")

    conflits = verifier_version(db, version_id)
    if conflits:
        raise ConflitsVersion(conflits)

    anciennes = db.scalars(select(VersionEmploiDuTemps).where(
        VersionEmploiDuTemps.promotion_id == version.promotion_id,
        VersionEmploiDuTemps.statut == StatutVersion.publiee,
        VersionEmploiDuTemps.id != version.id,
    ).with_for_update()).all()
    if len(anciennes) > 1:
        raise ValueError("Plusieurs versions publiées pour cette promotion.")
    ancienne_id = anciennes[0].id if anciennes else None
    # Conserver aussi les destinataires de la version précédente, par
    # exemple un enseignant dont toutes les séances ont été retirées.
    anciens_destinataires = (
        obtenir_destinataires_version(db, ancienne_id) if ancienne_id else []
    )
    for ancienne in anciennes:
        ancienne.statut = StatutVersion.archivee
    db.flush()

    version.statut = StatutVersion.publiee
    version.date_publication = datetime.now(timezone.utc)
    db.flush()

    destinataires = sorted(
        set(anciens_destinataires) | set(obtenir_destinataires_version(db, version.id))
    )
    generer_notifications(
        db,
        TypeEvenement.publication,
        destinataires,
        f"L'emploi du temps (version {version.numero_version}) est disponible.",
    )
    notifier_changements_version(db, ancienne_id, version.id)
    return version
