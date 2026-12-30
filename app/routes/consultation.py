"""API de consultation, disponibilites, notifications et exports SheCodes."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import select
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Creneau, Enseignant, Etudiant, Indisponibilite, Promotion,
    RoleUtilisateur, StatutVersion, Utilisateur, VersionEmploiDuTemps,
)
from app.schemas import (
    IndisponibiliteCreate, IndisponibiliteRead, IndisponibilitesUpdate,
    NotificationRead, VoeuRead, VoeuUpdate,
)
from app.security import get_current_user, require_role
from app.services.conflits import JOURS
from app.services.exports import exporter_emploi_du_temps
from app.services.notifications import lister_notifications, marquer_notification_lue


router = APIRouter(prefix="/api", tags=["consultation"])

ROLES_GESTION = (
    RoleUtilisateur.admin,
    RoleUtilisateur.scolarite,
    RoleUtilisateur.responsable_departement,
)
autoriser_enseignant = require_role(RoleUtilisateur.enseignant)


def _periode_valide(date_debut, date_fin):
    if date_debut is not None and date_fin is not None and date_fin < date_debut:
        raise HTTPException(status_code=422, detail="Periode invalide.")


def _verrouiller_planification(db):
    # Meme ordre de verrouillage que les routes seances et versions.
    # Les indisponibilites restent coherentes avec les controles de conflits.
    db.scalars(select(Promotion.id).order_by(Promotion.id).with_for_update()).all()


def _obtenir_enseignant(db, utilisateur, *, verrouiller=False):
    requete = select(Enseignant).where(Enseignant.id == utilisateur.id)
    if verrouiller:
        requete = requete.with_for_update().execution_options(populate_existing=True)
    enseignant = db.scalar(requete)
    if enseignant is None:
        raise HTTPException(status_code=404, detail="Profil enseignant introuvable.")
    return enseignant


def _nom_enseignant(enseignant):
    return f"{enseignant.nom} {enseignant.prenom}"


def _lire_indisponibilite(objet, enseignant, *, masquer_motif=False):
    modifications = {"enseignant_nom": _nom_enseignant(enseignant)}
    # La gestion a besoin des dates et creneaux, pas du motif personnel.
    if masquer_motif:
        modifications["motif"] = None
    return IndisponibiliteRead.model_validate(objet).model_copy(update=modifications)


def _verifier_creneau(db, donnees):
    if donnees.creneau_id is None:
        return
    creneau = db.get(Creneau, donnees.creneau_id)
    if creneau is None:
        raise HTTPException(status_code=422, detail="Creneau inexistant.")

    # Un creneau hebdomadaire doit correspondre a au moins un jour
    # compris dans la plage choisie.
    jour = creneau.jour_semaine.strip().lower()
    if jour not in JOURS:
        raise HTTPException(status_code=422, detail="Jour du creneau invalide.")
    decalage = (JOURS.index(jour) - donnees.date_debut.weekday()) % 7
    if decalage > (donnees.date_fin - donnees.date_debut).days:
        raise HTTPException(
            status_code=422, detail="Le jour du creneau ne correspond pas aux dates."
        )


def _cle_indisponibilite(objet):
    return (objet.creneau_id, objet.date_debut, objet.date_fin)


def _erreur_sql(db):
    db.rollback()
    raise HTTPException(
        status_code=409, detail="Contrainte de base de donnees non respectee."
    ) from None


@router.get("/indisponibilites", response_model=list[IndisponibiliteRead])
def consulter_indisponibilites(
    date_debut: date | None = None,
    date_fin: date | None = None,
    version_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(get_current_user),
):
    _periode_valide(date_debut, date_fin)
    requete = select(Indisponibilite, Enseignant).join(
        Enseignant, Indisponibilite.enseignant_id == Enseignant.id
    )

    gestion = utilisateur.role in ROLES_GESTION
    if utilisateur.role == RoleUtilisateur.enseignant:
        requete = requete.where(Indisponibilite.enseignant_id == utilisateur.id)
    elif not gestion:
        raise HTTPException(status_code=403, detail="Acces refuse aux indisponibilites.")
    elif version_id is not None:
        if db.get(VersionEmploiDuTemps, version_id) is None:
            raise HTTPException(status_code=404, detail="Version introuvable.")
        # Tous les enseignants restent visibles pour preparer un brouillon,
        # meme ceux qui n'ont pas encore de seance dans cette version.

    # Intersection des dates avec la periode consultee.
    if date_debut is not None:
        requete = requete.where(Indisponibilite.date_fin >= date_debut)
    if date_fin is not None:
        requete = requete.where(Indisponibilite.date_debut <= date_fin)

    requete = requete.order_by(Indisponibilite.date_debut, Indisponibilite.id)
    return [
        _lire_indisponibilite(objet, enseignant, masquer_motif=gestion)
        for objet, enseignant in db.execute(requete).all()
    ]


@router.post("/indisponibilites", status_code=201, response_model=IndisponibiliteRead)
def declarer_indisponibilite(
    donnees: IndisponibiliteCreate,
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(autoriser_enseignant),
):
    _verrouiller_planification(db)
    enseignant = _obtenir_enseignant(db, utilisateur, verrouiller=True)
    _verifier_creneau(db, donnees)
    existantes = db.scalars(select(Indisponibilite).where(
        Indisponibilite.enseignant_id == enseignant.id
    )).all()
    if any(_cle_indisponibilite(i) == _cle_indisponibilite(donnees) for i in existantes):
        raise HTTPException(status_code=409, detail="Indisponibilite deja declaree.")

    objet = Indisponibilite(
        enseignant_id=enseignant.id, validee=False, **donnees.model_dump()
    )
    db.add(objet)
    try:
        db.flush()
        resultat = _lire_indisponibilite(objet, enseignant)
        db.commit()
        return resultat
    except (IntegrityError, DataError):
        _erreur_sql(db)


@router.put("/indisponibilites", response_model=list[IndisponibiliteRead])
def enregistrer_indisponibilites(
    donnees: IndisponibilitesUpdate,
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(autoriser_enseignant),
):
    _verrouiller_planification(db)
    enseignant = _obtenir_enseignant(db, utilisateur, verrouiller=True)

    existantes = {
        i.id: i for i in db.scalars(select(Indisponibilite).where(
            Indisponibilite.enseignant_id == enseignant.id
        )).all()
    }

    # Tout verifier avant de modifier ou supprimer une declaration.
    for declaration in donnees.root:
        if declaration.id is not None and declaration.id not in existantes:
            raise HTTPException(status_code=404, detail="Indisponibilite introuvable.")
        _verifier_creneau(db, declaration)

    ids_conserves = {i.id for i in donnees.root if i.id is not None}
    resultat_objets = []

    for declaration in donnees.root:
        valeurs = declaration.model_dump(exclude={"id"})
        if declaration.id is None:
            objet = Indisponibilite(
                enseignant_id=enseignant.id, validee=False, **valeurs
            )
            db.add(objet)
        else:
            objet = existantes[declaration.id]
            if any(getattr(objet, champ) != valeur for champ, valeur in valeurs.items()):
                for champ, valeur in valeurs.items():
                    setattr(objet, champ, valeur)
                objet.validee = False
        resultat_objets.append(objet)

    # Le frontend transmet le tableau complet, meme s'il est vide.
    for identifiant, objet in existantes.items():
        if identifiant not in ids_conserves:
            db.delete(objet)

    try:
        db.flush()
        resultat = [_lire_indisponibilite(i, enseignant) for i in resultat_objets]
        db.commit()
        return resultat
    except (IntegrityError, DataError):
        _erreur_sql(db)


def _voeu_lu(enseignant):
    donnees = enseignant.voeux
    voeu = donnees.get("voeu") if isinstance(donnees, dict) else None
    if voeu not in ("matin", "apresmidi", "aucun"):
        voeu = "aucun"
    return VoeuRead(voeu=voeu, charge_horaire_max=enseignant.charge_horaire_max)


@router.get("/voeux", response_model=VoeuRead)
def consulter_voeux(
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(autoriser_enseignant),
):
    return _voeu_lu(_obtenir_enseignant(db, utilisateur))


@router.put("/voeux", response_model=VoeuRead)
def enregistrer_voeux(
    donnees: VoeuUpdate,
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(autoriser_enseignant),
):
    enseignant = _obtenir_enseignant(db, utilisateur, verrouiller=True)
    # Preserver les autres informations JSON deja enregistrees.
    anciens = enseignant.voeux
    valeurs = dict(anciens) if isinstance(anciens, dict) else {}
    if isinstance(anciens, list) and anciens:
        valeurs["anciens_voeux"] = anciens
    valeurs["voeu"] = donnees.voeu
    enseignant.voeux = valeurs

    try:
        resultat = _voeu_lu(enseignant)
        db.commit()
        return resultat
    except (IntegrityError, DataError):
        _erreur_sql(db)


@router.get("/notifications", response_model=list[NotificationRead])
def consulter_notifications(
    non_lues_uniquement: bool = False,
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(get_current_user),
):
    return lister_notifications(
        db, utilisateur.id, non_lues_uniquement=non_lues_uniquement
    )


@router.patch("/notifications/{notification_id}/lue", response_model=NotificationRead)
def lire_notification(
    notification_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(get_current_user),
):
    try:
        notification = marquer_notification_lue(db, notification_id, utilisateur.id)
        if notification is None:
            raise HTTPException(status_code=404, detail="Notification introuvable.")
        resultat = NotificationRead.model_validate(notification)
        db.commit()
        return resultat
    except (IntegrityError, DataError):
        _erreur_sql(db)


@router.get("/exports/{format_export}")
def exporter_edt(
    format_export: str,
    date_debut: date | None = None,
    date_fin: date | None = None,
    version_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(get_current_user),
):
    _periode_valide(date_debut, date_fin)
    filtres = {"date_debut": date_debut, "date_fin": date_fin}

    gestion = utilisateur.role in ROLES_GESTION
    if gestion:
        if version_id is None:
            raise HTTPException(status_code=422, detail="Choisissez une version publiee.")
    elif utilisateur.role == RoleUtilisateur.enseignant:
        filtres["enseignant_id"] = utilisateur.id
    elif utilisateur.role == RoleUtilisateur.etudiant:
        etudiant = db.get(Etudiant, utilisateur.id)
        if etudiant is None or etudiant.groupe_id is None:
            raise HTTPException(status_code=409, detail="Aucun groupe affecte.")
        filtres["groupe_id"] = etudiant.groupe_id
    else:
        raise HTTPException(status_code=403, detail="Export non autorise.")

    # Une version privee ne doit jamais etre exportee.
    if version_id is not None:
        version = db.get(VersionEmploiDuTemps, version_id)
        if version is None or (not gestion and version.statut != StatutVersion.publiee):
            raise HTTPException(status_code=404, detail="Version publiee introuvable.")
        if version.statut != StatutVersion.publiee:
            raise HTTPException(status_code=409, detail="Seules les versions publiees sont exportables.")
        filtres["version_id"] = version_id

    try:
        contenu, type_mime, nom_fichier = exporter_emploi_du_temps(db, format_export, **filtres)
    except ValueError as erreur:
        raise HTTPException(status_code=422, detail=str(erreur)) from None

    return Response(
        content=contenu,
        media_type=type_mime,
        headers={
            "Content-Disposition": f'attachment; filename="{nom_fichier}"',
            "Cache-Control": "private, no-store",
        },
    )
