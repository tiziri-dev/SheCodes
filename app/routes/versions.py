"""API du cycle de vie des versions d'emploi du temps SheCodes."""

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import select
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Module, Promotion, RoleUtilisateur, Salle, Seance, StatutSeance,
    StatutVersion, Utilisateur, VersionEmploiDuTemps,
)
from app.schemas import ConflitsRead, VersionCreate, VersionRead
from app.security import require_role
from app.services.versions import (
    ConflitsVersion, creer_version as creer_brouillon, lister_versions,
    publier_version as publier, rouvrir_version as rouvrir,
    valider_version as valider, verifier_version,
)


router = APIRouter(prefix="/api/versions", tags=["versions"])

autoriser_gestion = require_role(
    RoleUtilisateur.admin, RoleUtilisateur.scolarite,
    RoleUtilisateur.responsable_departement,
)
autoriser_edition = require_role(RoleUtilisateur.admin, RoleUtilisateur.scolarite)
autoriser_validation = require_role(RoleUtilisateur.responsable_departement)


def _verrouiller_planification(db):
    # Meme ordre que les routes seances et le service de publication.
    db.scalars(select(Promotion.id).order_by(Promotion.id).with_for_update()).all()


def _obtenir_version(db, version_id, *, verrouiller=False):
    requete = select(VersionEmploiDuTemps).where(VersionEmploiDuTemps.id == version_id)
    if verrouiller:
        requete = requete.with_for_update().execution_options(populate_existing=True)
    version = db.scalar(requete)
    if version is None:
        raise HTTPException(status_code=404, detail="Version introuvable.")
    return version


def _types_incompatibles(db, version_id):
    # Complement au service de conflits : respecter aussi le type de salle
    # requis par le module, comme dans la route de creation d'une seance.
    ids = db.scalars(
        select(Seance.id)
        .join(Module, Seance.module_id == Module.id)
        .join(Salle, Seance.salle_id == Salle.id)
        .where(
            Seance.version_id == version_id,
            Seance.statut != StatutSeance.annulee,
            Salle.type_salle != Module.type_salle_requis,
        )
        .order_by(Seance.id)
    ).all()
    return [f"Seance {identifiant} : type de salle incompatible." for identifiant in ids]


def _enregistrer(db, version):
    # Construire la reponse avant le commit pour garder une transaction unique.
    resultat = VersionRead.model_validate(version)
    db.commit()
    return resultat


def _erreur_sql(db):
    db.rollback()
    raise HTTPException(
        status_code=409, detail="Contrainte de base de donnees non respectee."
    ) from None


def _transition(db, version_id, operation, statuts_autorises, *, controler_types=False):
    _verrouiller_planification(db)
    version = _obtenir_version(db, version_id, verrouiller=True)

    if version.statut not in statuts_autorises:
        raise HTTPException(status_code=409, detail="Transition de statut non autorisee.")

    try:
        # Une publication deja effectuee reste idempotente. Ne pas
        # reverifier ni envoyer de notifications sur la repetition.
        if controler_types and version.statut != StatutVersion.publiee:
            conflits = _types_incompatibles(db, version_id)
            if conflits:
                raise ConflitsVersion(conflits)

        resultat = operation(db, version_id)
        return _enregistrer(db, resultat)
    except ConflitsVersion as erreur:
        db.rollback()
        raise HTTPException(status_code=409, detail=erreur.conflits) from None
    except ValueError as erreur:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(erreur)) from None
    except (IntegrityError, DataError):
        _erreur_sql(db)


@router.get("", response_model=list[VersionRead])
def obtenir_versions(
    promotion_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_gestion),
):
    return lister_versions(db, promotion_id)


@router.post("", response_model=VersionRead, status_code=201)
def creer_version(
    donnees: VersionCreate,
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(autoriser_edition),
):
    _verrouiller_planification(db)
    if db.get(Promotion, donnees.promotion_id) is None:
        raise HTTPException(status_code=404, detail="Promotion introuvable.")

    if donnees.version_source_id is not None:
        source = _obtenir_version(db, donnees.version_source_id, verrouiller=True)
        if source.promotion_id != donnees.promotion_id:
            raise HTTPException(status_code=422, detail="Promotion de la copie incompatible.")

    try:
        version = creer_brouillon(
            db,
            promotion_id=donnees.promotion_id,
            createur_id=utilisateur.id,
            libelle=donnees.libelle,
            version_source_id=donnees.version_source_id,
        )
        return _enregistrer(db, version)
    except ValueError as erreur:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(erreur)) from None
    except (IntegrityError, DataError):
        _erreur_sql(db)


@router.get("/{version_id}/conflits", response_model=ConflitsRead)
def controler_version(
    version_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_gestion),
):
    version = _obtenir_version(db, version_id)
    if version.statut == StatutVersion.archivee:
        raise HTTPException(status_code=409, detail="Version archivee non modifiable.")

    conflits = verifier_version(db, version_id)
    conflits.extend(_types_incompatibles(db, version_id))
    return ConflitsRead(conflits=list(dict.fromkeys(conflits)))


@router.post("/{version_id}/valider", response_model=VersionRead)
def valider_version(
    version_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_validation),
):
    return _transition(
        db, version_id, valider, {StatutVersion.brouillon},
        controler_types=True,
    )


@router.post("/{version_id}/rouvrir", response_model=VersionRead)
def rouvrir_version(
    version_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_edition),
):
    return _transition(db, version_id, rouvrir, {StatutVersion.en_validation})


@router.post("/{version_id}/publier", response_model=VersionRead)
def publier_version(
    version_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_edition),
):
    # Le service publier_version archive l'ancienne version et cree
    # les notifications de publication dans cette meme transaction.
    return _transition(
        db, version_id, publier,
        {StatutVersion.en_validation, StatutVersion.publiee},
        controler_types=True,
    )
