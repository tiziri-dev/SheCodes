"""API de consultation, planification et conflits des seances SheCodes."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import ValidationError
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Creneau, Enseignant, Etudiant, Groupe, Module, Promotion, RoleUtilisateur,
    Salle, Seance, Section, StatutSeance, StatutVersion, TypeSalle,
    Utilisateur, VersionEmploiDuTemps,
)
from app.schemas import (
    ConflitsRead, CreneauDisponibleRead, SeanceCreate,
    SeancePatch, SeanceRead, SeanceUpdate,
)
from app.security import get_current_user, require_role
from app.services.conflits import suggerer_creneaux_libres, verifier_conflits

from app.schemas.realisation import RealisationCreate, RealisationRead

from app.services.realisations import (
    ConflitRealisation,
    RealisationInterdite,
    RealisationIntrouvable,
    RealisationInvalide,
    confirmer_realisation,
    obtenir_realisation,
)

router = APIRouter(prefix="/api", tags=["seances"])

ROLES_GESTION = (
    RoleUtilisateur.admin,
    RoleUtilisateur.scolarite,
    RoleUtilisateur.responsable_departement,
)

autoriser_gestion = require_role(*ROLES_GESTION)
autoriser_edition = require_role(RoleUtilisateur.admin, RoleUtilisateur.scolarite)


def _requete_lecture():
    """Enrichit les seances avec les libelles attendus par le frontend."""
    return (
        select(
            Seance,
            Module.intitule,
            Utilisateur.nom,
            Utilisateur.prenom,
            Groupe.code,
            Section.code,
            Salle.bloc,
            Salle.numero,
        )
        .join(VersionEmploiDuTemps, Seance.version_id == VersionEmploiDuTemps.id)
        .join(Module, Seance.module_id == Module.id)
        .outerjoin(Utilisateur, Seance.enseignant_id == Utilisateur.id)
        .outerjoin(Groupe, Seance.groupe_id == Groupe.id)
        .outerjoin(
            Section,
            Section.id == func.coalesce(Seance.section_id, Groupe.section_id),
        )
        .outerjoin(Salle, Seance.salle_id == Salle.id)
    )


def _vers_reponse(ligne):
    seance, module, nom, prenom, groupe, section, bloc, numero = ligne
    return SeanceRead.model_validate(seance).model_copy(update={
        "module_nom": module,
        "enseignant_nom": " ".join(v for v in (nom, prenom) if v) or None,
        "groupe_nom": " / ".join(v for v in (section, groupe) if v) if groupe else None,
        "section_nom": section,
        "salle_nom": " / ".join(v for v in (bloc, numero) if v) or None,
    })


def _lire_seance(db, identifiant):
    ligne = db.execute(_requete_lecture().where(Seance.id == identifiant)).one_or_none()
    if ligne is None:
        raise HTTPException(status_code=404, detail="Seance introuvable.")
    return _vers_reponse(ligne)


def _obtenir_version(db, version_id, *, verrouiller=False, brouillon=False):
    requete = select(VersionEmploiDuTemps).where(VersionEmploiDuTemps.id == version_id)
    if verrouiller:
        requete = requete.with_for_update().execution_options(populate_existing=True)
    version = db.scalar(requete)
    if version is None:
        raise HTTPException(status_code=404, detail="Version introuvable.")
    if brouillon and version.statut != StatutVersion.brouillon:
        raise HTTPException(status_code=409, detail="Seul un brouillon est modifiable.")
    return version


def _verrouiller_planification(db):
    # Meme ordre de verrouillage que publier_version dans services/versions.py.
    # PostgreSQL serialise ainsi les ecritures et publications concurrentes.
    db.scalars(select(Promotion.id).order_by(Promotion.id).with_for_update()).all()


def _verifier_ressources(db, donnees, *, verrouiller=False):
    """Controle les references, y compris celles non traitees par le service."""
    ressources = {}
    for champ, modele in (
        ("module_id", Module),
        ("enseignant_id", Enseignant),
        ("salle_id", Salle),
        ("creneau_id", Creneau),
        ("groupe_id", Groupe),
        ("section_id", Section),
    ):
        identifiant = donnees.get(champ)
        if identifiant is None:
            continue
        requete = select(modele).where(modele.id == identifiant)
        if verrouiller:
            requete = requete.with_for_update().execution_options(populate_existing=True)
        objet = db.scalar(requete)
        if objet is None:
            raise HTTPException(status_code=422, detail=f"Reference inexistante : {champ}.")
        ressources[champ] = objet

    # Verrouiller aussi la section du groupe afin de stabiliser sa promotion.
    groupe = ressources.get("groupe_id")
    if verrouiller and groupe is not None and "section_id" not in ressources:
        db.scalar(select(Section).where(Section.id == groupe.section_id).with_for_update())
    return ressources


def _chercher_conflits(db, donnees, seance_id=None, *, verrouiller=False):
    ressources = _verifier_ressources(db, donnees, verrouiller=verrouiller)
    try:
        conflits = verifier_conflits(db, donnees, seance_id=seance_id)
    except ValueError as erreur:
        raise HTTPException(status_code=422, detail=str(erreur)) from None

    # Le type de salle exige par le module est aussi utilise par les suggestions.
    if donnees.get("statut") != StatutSeance.annulee:
        if ressources["salle_id"].type_salle != ressources["module_id"].type_salle_requis:
            conflits.append("Type de salle incompatible avec le module.")
    return list(dict.fromkeys(conflits))


def _refuser_conflits(conflits):
    if conflits:
        raise HTTPException(status_code=409, detail=conflits)


def _enregistrer(db, seance):
    try:
        db.flush()
        resultat = _lire_seance(db, seance.id)
        db.commit()
        return resultat
    except (IntegrityError, DataError):
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Contrainte de base de donnees non respectee."
        ) from None


@router.get("/seances", response_model=list[SeanceRead])
def lister_seances(
    date_debut: date | None = None,
    date_fin: date | None = None,
    version_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(get_current_user),
):
    if date_debut is not None and date_fin is not None and date_fin < date_debut:
        raise HTTPException(status_code=422, detail="Periode de consultation invalide.")

    requete = _requete_lecture()

    if utilisateur.role in ROLES_GESTION:
        # Sans choix explicite, la vue de gestion consulte les EDT publies.
        if version_id is not None:
            _obtenir_version(db, version_id)
    else:
        # Le perimetre de consultation provient de la session authentifiee.
        if utilisateur.role == RoleUtilisateur.enseignant:
            requete = requete.where(Seance.enseignant_id == utilisateur.id)
        elif utilisateur.role == RoleUtilisateur.etudiant:
            etudiant = db.get(Etudiant, utilisateur.id)
            if etudiant is None or etudiant.groupe_id is None:
                return []
            groupe = db.get(Groupe, etudiant.groupe_id)
            if groupe is None:
                return []
            requete = requete.where(or_(
                Seance.groupe_id == groupe.id,
                and_(Seance.groupe_id.is_(None), Seance.section_id == groupe.section_id),
            ))
        else:
            raise HTTPException(status_code=403, detail="Role non autorise.")

        # Un identifiant de version fourni par le client ne donne jamais
        # acces a un brouillon ou a une version archivee.
        requete = requete.where(VersionEmploiDuTemps.statut == StatutVersion.publiee)
        requete = requete.where(Seance.statut != StatutSeance.annulee)

    if version_id is not None:
        requete = requete.where(Seance.version_id == version_id)
    elif utilisateur.role in ROLES_GESTION:
        requete = requete.where(VersionEmploiDuTemps.statut == StatutVersion.publiee)

    if date_debut is not None:
        requete = requete.where(Seance.date_seance >= date_debut)
    if date_fin is not None:
        requete = requete.where(Seance.date_seance <= date_fin)

    requete = requete.order_by(Seance.date_seance, Seance.creneau_id, Seance.id)
    return [_vers_reponse(ligne) for ligne in db.execute(requete).all()]


@router.post("/seances/check-conflicts", response_model=ConflitsRead)
def controler_conflits(
    donnees: SeanceCreate,
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_edition),
):
    _obtenir_version(db, donnees.version_id, brouillon=True)
    valeurs = donnees.model_dump()
    valeurs["statut"] = StatutSeance.validee
    return ConflitsRead(conflits=_chercher_conflits(db, valeurs))


@router.post("/seances", status_code=201, response_model=SeanceRead)
def creer_seance(
    donnees: SeanceCreate,
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_edition),
):
    _verrouiller_planification(db)
    _obtenir_version(db, donnees.version_id, verrouiller=True, brouillon=True)
    valeurs = donnees.model_dump()
    valeurs["statut"] = StatutSeance.validee
    _refuser_conflits(_chercher_conflits(db, valeurs, verrouiller=True))
    seance = Seance(**valeurs)
    db.add(seance)
    # Le brouillon est prive. Pas de notification publique avant publication.
    return _enregistrer(db, seance)


def _modifier_seance(db, identifiant, nouvelles_valeurs):
    _verrouiller_planification(db)

    version_id = db.scalar(select(Seance.version_id).where(Seance.id == identifiant))
    if version_id is None:
        raise HTTPException(status_code=404, detail="Seance introuvable.")

    _obtenir_version(db, version_id, verrouiller=True, brouillon=True)
    seance = db.scalar(
        select(Seance).where(Seance.id == identifiant)
        .with_for_update().execution_options(populate_existing=True)
    )
    if seance is None:
        raise HTTPException(status_code=404, detail="Seance introuvable.")

    # En PATCH, fusionner uniquement les champs explicitement envoyes.
    valeurs = {champ: getattr(seance, champ) for champ in SeanceUpdate.model_fields}
    valeurs.update(nouvelles_valeurs)
    try:
        valeurs = SeanceUpdate.model_validate(valeurs).model_dump()
    except ValidationError as erreur:
        raise HTTPException(
            status_code=422,
            detail=erreur.errors(include_input=False, include_context=False, include_url=False),
        ) from None

    donnees_conflits = dict(valeurs, version_id=version_id)
    _refuser_conflits(_chercher_conflits(
        db, donnees_conflits, seance_id=identifiant, verrouiller=True,
    ))
    for champ, valeur in valeurs.items():
        setattr(seance, champ, valeur)

    # Annulation = statut annulee, sans supprimer la seance ni son historique.
    return _enregistrer(db, seance)


@router.put("/seances/{identifiant}", response_model=SeanceRead)
def modifier_seance(
    donnees: SeanceUpdate,
    identifiant: int = Path(..., gt=0),
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_edition),
):
    return _modifier_seance(db, identifiant, donnees.model_dump())


@router.patch("/seances/{identifiant}", response_model=SeanceRead)
def modifier_seance_partiellement(
    donnees: SeancePatch,
    identifiant: int = Path(..., gt=0),
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_edition),
):
    return _modifier_seance(db, identifiant, donnees.model_dump(exclude_unset=True))



@router.get("/creneaux/disponibles", response_model=list[CreneauDisponibleRead])
def proposer_creneaux(
    enseignant_id: int = Query(..., gt=0),
    effectif: int | None = Query(default=None, gt=0),
    groupe_id: int | None = Query(default=None, gt=0),
    section_id: int | None = Query(default=None, gt=0),
    date_seance: date | None = None,
    version_id: int | None = Query(default=None, gt=0),
    type_salle: TypeSalle | None = None,
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_edition),
):
    if (groupe_id is None) == (section_id is None):
        raise HTTPException(
            status_code=422,
            detail="Sélectionnez un groupe ou une section, mais pas les deux.",
        )

    if version_id is not None:
        _obtenir_version(db, version_id, brouillon=True)

    try:
        return suggerer_creneaux_libres(
            db,
            groupe_id,
            enseignant_id,
            effectif,
            section_id=section_id,
            date_seance=date_seance,
            version_id=version_id,
            type_salle=type_salle,
        )
    except ValueError as erreur:
        raise HTTPException(status_code=422, detail=str(erreur)) from None


@router.get("/seances/{identifiant}/realisation", response_model=RealisationRead | None)
def lire_realisation_seance(
    identifiant: int = Path(..., gt=0),
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_gestion),
):
    try:
        return obtenir_realisation(db, identifiant)
    except RealisationIntrouvable as erreur:
        raise HTTPException(status_code=404, detail=str(erreur)) from None


@router.put("/seances/{identifiant}/realisation", response_model=RealisationRead)
def confirmer_realisation_seance(
    donnees: RealisationCreate,
    identifiant: int = Path(..., gt=0),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(autoriser_edition),
):
    try:
        realisation = confirmer_realisation(
            db, identifiant, donnees.duree_minutes, utilisateur.id,
        )
        resultat = RealisationRead.model_validate(realisation)
        db.commit()
        return resultat
    except RealisationIntrouvable as erreur:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(erreur)) from None
    except RealisationInterdite as erreur:
        db.rollback()
        raise HTTPException(status_code=403, detail=str(erreur)) from None
    except (RealisationInvalide, ConflitRealisation) as erreur:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(erreur)) from None
    except (IntegrityError, DataError):
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Contrainte de base de donnees non respectee."
        ) from None