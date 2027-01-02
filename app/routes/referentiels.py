
"""API des referentiels et de l'import CSV de SheCodes."""

import secrets

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Path, Response, UploadFile
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Creneau,
    Enseignant,
    Etudiant,
    Groupe,
    Indisponibilite,
    Module,
    Notification,
    Promotion,
    RoleUtilisateur,
    Salle,
    Seance,
    Section,
    Utilisateur,
    VersionEmploiDuTemps,
)
from app.schemas import (
    CreneauCreate,
    CreneauRead,
    CreneauUpdate,
    EnseignantCreate,
    EnseignantRead,
    EnseignantUpdate,
    EtudiantCreate,
    EtudiantRead,
    EtudiantUpdate,
    GroupeCreate,
    GroupeRead,
    GroupeUpdate,
    ModuleCreate,
    ModuleRead,
    ModuleUpdate,
    PromotionCreate,
    PromotionRead,
    PromotionUpdate,
    ResultatImport,
    SalleCreate,
    SalleRead,
    SalleUpdate,
    SectionCreate,
    SectionRead,
    SectionUpdate,
)
from app.security import get_current_user, hash_password, require_role
from app.services.csv_import import TAILLE_MAX, colonnes_csv, importer_csv


router = APIRouter(prefix="/api/referentiels", tags=["referentiels"])

ROLES_GESTION = (
    RoleUtilisateur.admin,
    RoleUtilisateur.scolarite,
    RoleUtilisateur.responsable_departement,
)

autoriser_edition = require_role(
    RoleUtilisateur.admin,
    RoleUtilisateur.scolarite,
)

# Huit referentiels geres par les routes CRUD generiques.
REFERENTIELS = {
    "promotions": (Promotion, PromotionCreate, PromotionUpdate, PromotionRead),
    "sections": (Section, SectionCreate, SectionUpdate, SectionRead),
    "groupes": (Groupe, GroupeCreate, GroupeUpdate, GroupeRead),
    "salles": (Salle, SalleCreate, SalleUpdate, SalleRead),
    "creneaux": (Creneau, CreneauCreate, CreneauUpdate, CreneauRead),
    "modules": (Module, ModuleCreate, ModuleUpdate, ModuleRead),
    "enseignants": (Enseignant, EnseignantCreate, EnseignantUpdate, EnseignantRead),
    "etudiants": (Etudiant, EtudiantCreate, EtudiantUpdate, EtudiantRead),
}

# Les suppressions en cascade ne doivent pas effacer un EDT existant.
REFERENCES = {
    "promotions": (
        Section.promotion_id,
        VersionEmploiDuTemps.promotion_id,
    ),
    "sections": (
        Groupe.section_id,
        Seance.section_id,
    ),
    "groupes": (
        Etudiant.groupe_id,
        Seance.groupe_id,
    ),
    "salles": (
        Seance.salle_id,
    ),
    "creneaux": (
        Seance.creneau_id,
        Indisponibilite.creneau_id,
    ),
    "modules": (
        Seance.module_id,
    ),
    "enseignants": (
        Seance.enseignant_id,
        Indisponibilite.enseignant_id,
        Notification.destinataire_id,
        VersionEmploiDuTemps.createur_id,
    ),
    "etudiants": (
        Notification.destinataire_id,
    ),
}

# Les modifications structurelles d'un referentiel utilise pourraient
# invalider des seances deja planifiees : elles sont refusees par prudence.
CHAMPS_STRUCTURELS = {
    "sections": {"promotion_id", "effectif"},
    "groupes": {"section_id", "effectif"},
    "salles": {"type_salle", "capacite", "equipements"},
    "creneaux": {"jour_semaine", "heure_debut", "heure_fin"},
    "modules": {"type_salle_requis", "equipements_requis"},
}


def _configuration(ressource):
    if ressource not in REFERENTIELS:
        raise HTTPException(status_code=404, detail="Referentiel inconnu.")
    return REFERENTIELS[ressource]


def _verifier_droit_lecture(ressource, utilisateur):
    # Le calendrier de consultation a besoin des creneaux pour tous les roles.
    if ressource != "creneaux" and utilisateur.role not in ROLES_GESTION:
        raise HTTPException(
            status_code=403,
            detail="Acces refuse a ce referentiel.",
        )


def _valider(schema, donnees):
    try:
        return schema.model_validate(donnees).model_dump()
    except ValidationError as erreur:
        details = erreur.errors(
            include_url=False,
            include_context=False,
            include_input=False,
        )
        raise HTTPException(status_code=422, detail=details) from None


def _verifier_references(db, donnees):
    if (
        "promotion_id" in donnees
        and donnees["promotion_id"] is not None
        and db.get(Promotion, donnees["promotion_id"]) is None
    ):
        raise HTTPException(
            status_code=422,
            detail="Promotion inexistante.",
        )

    if (
        "section_id" in donnees
        and donnees["section_id"] is not None
        and db.get(Section, donnees["section_id"]) is None
    ):
        raise HTTPException(
            status_code=422,
            detail="Section inexistante.",
        )

    if (
        "groupe_id" in donnees
        and donnees["groupe_id"] is not None
        and db.get(Groupe, donnees["groupe_id"]) is None
    ):
        raise HTTPException(
            status_code=422,
            detail="Groupe inexistant.",
        )


def _verifier_email(db, email, identifiant=None):
    # Les emails utilises pour la connexion doivent etre uniques, sans casse.
    requete = select(Utilisateur.id).where(
        func.lower(Utilisateur.email) == email.lower()
    )

    if identifiant is not None:
        requete = requete.where(Utilisateur.id != identifiant)

    if db.scalar(requete.limit(1)) is not None:
        raise HTTPException(
            status_code=409,
            detail="Email deja utilise.",
        )


def _obtenir_objet(db, modele, identifiant, *, verrouiller=False):
    requete = select(modele).where(modele.id == identifiant)

    if verrouiller:
        requete = requete.with_for_update()

    objet = db.scalar(requete)

    if objet is None:
        raise HTTPException(
            status_code=404,
            detail="Enregistrement introuvable.",
        )

    return objet


def _est_reference(db, ressource, identifiant):
    return any(
        db.scalar(
            select(colonne)
            .where(colonne == identifiant)
            .limit(1)
        ) is not None
        for colonne in REFERENCES[ressource]
    )


def _lire(schema, objet):
    return schema.model_validate(objet).model_dump(mode="json")


def _conflit_sql(db):
    db.rollback()
    raise HTTPException(
        status_code=409,
        detail="Doublon ou contrainte de base de donnees non respectee.",
    ) from None


def _enregistrer(db, objet, schema):
    try:
        db.flush()
        resultat = _lire(schema, objet)
        db.commit()
        return resultat
    except (IntegrityError, DataError):
        _conflit_sql(db)


# Les routes specifiques a l'import doivent preceder les routes generiques.
@router.get("/{ressource}/colonnes-csv")
def obtenir_colonnes_csv(
    ressource: str,
    _utilisateur: Utilisateur = Depends(autoriser_edition),
):
    _configuration(ressource)
    return colonnes_csv(ressource)


@router.post("/import-csv", response_model=ResultatImport)
def importer_referentiel_csv(
    response: Response,
    ressource: str = Form(...),
    fichier: UploadFile = File(...),
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_edition),
):
    _configuration(ressource)

    contenu = fichier.file.read(TAILLE_MAX + 1)

    if len(contenu) > TAILLE_MAX:
        raise HTTPException(
            status_code=413,
            detail="Le fichier CSV depasse 5 Mio.",
        )

    try:
        resultat = importer_csv(db, ressource, contenu)

        if resultat["erreurs"]:
            db.rollback()
            response.status_code = 422
        else:
            db.commit()

        return resultat

    except (IntegrityError, DataError):
        _conflit_sql(db)

    except ValueError as erreur:
        db.rollback()
        raise HTTPException(
            status_code=422,
            detail=str(erreur),
        ) from None


@router.get("/{ressource}")
def lister_referentiel(
    ressource: str,
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(get_current_user),
):
    modele, _, _, schema_read = _configuration(ressource)
    _verifier_droit_lecture(ressource, utilisateur)

    objets = db.scalars(
        select(modele).order_by(modele.id)
    ).all()

    return [_lire(schema_read, objet) for objet in objets]


@router.get("/{ressource}/{identifiant}")
def lire_referentiel(
    ressource: str,
    identifiant: int = Path(..., gt=0),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(get_current_user),
):
    modele, _, _, schema_read = _configuration(ressource)
    _verifier_droit_lecture(ressource, utilisateur)

    objet = _obtenir_objet(db, modele, identifiant)

    return _lire(schema_read, objet)


@router.post("/{ressource}", status_code=201)
def creer_referentiel(
    ressource: str,
    donnees: dict = Body(...),
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_edition),
):
    modele, schema_create, _, schema_read = _configuration(ressource)

    valeurs = _valider(schema_create, donnees)
    _verifier_references(db, valeurs)

    if modele in (Enseignant, Etudiant):
        _verifier_email(db, valeurs["email"])

        role = (
            RoleUtilisateur.enseignant
            if modele is Enseignant
            else RoleUtilisateur.etudiant
        )

        # Le compte est cree inactif avec un mot de passe aleatoire hache.
        # Son activation releve de l'administration.
        valeurs.update(
            role=role,
            actif=False,
            mot_de_passe_hash=hash_password(
                secrets.token_urlsafe(32)
            ),
        )

    objet = modele(**valeurs)
    db.add(objet)

    return _enregistrer(db, objet, schema_read)


@router.put("/{ressource}/{identifiant}")
def modifier_referentiel(
    ressource: str,
    identifiant: int = Path(..., gt=0),
    donnees: dict = Body(...),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(autoriser_edition),
):
    modele, _, schema_update, schema_read = _configuration(ressource)

    valeurs = _valider(schema_update, donnees)

    objet = _obtenir_objet(
        db,
        modele,
        identifiant,
        verrouiller=True,
    )

    _verifier_references(db, valeurs)

    modifications = {
        champ
        for champ, valeur in valeurs.items()
        if getattr(objet, champ) != valeur
    }

    if modifications & CHAMPS_STRUCTURELS.get(ressource, set()):
        if _est_reference(db, ressource, identifiant):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Modification structurelle impossible : "
                    "referentiel utilise."
                ),
            )

    if modele in (Enseignant, Etudiant):
        if modifications & {"email", "matricule"}:
            if utilisateur.role != RoleUtilisateur.admin:
                raise HTTPException(
                    status_code=403,
                    detail=(
                        "Seul un administrateur peut modifier "
                        "ces identifiants."
                    ),
                )

        _verifier_email(
            db,
            valeurs["email"],
            identifiant,
        )

    for champ, valeur in valeurs.items():
        setattr(objet, champ, valeur)

    return _enregistrer(db, objet, schema_read)


@router.delete(
    "/{ressource}/{identifiant}",
    status_code=204,
    response_class=Response,
)
def supprimer_referentiel(
    ressource: str,
    identifiant: int = Path(..., gt=0),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(autoriser_edition),
):
    modele, _, _, _ = _configuration(ressource)

    if modele in (Enseignant, Etudiant):
        if utilisateur.role != RoleUtilisateur.admin:
            raise HTTPException(
                status_code=403,
                detail=(
                    "Seul un administrateur peut supprimer "
                    "un compte enseignant ou etudiant."
                ),
            )

    objet = _obtenir_objet(
        db,
        modele,
        identifiant,
        verrouiller=True,
    )

    if _est_reference(db, ressource, identifiant):
        raise HTTPException(
            status_code=409,
            detail="Referentiel utilise, suppression refusee.",
        )

    try:
        db.delete(objet)
        db.commit()

    except (IntegrityError, DataError):
        _conflit_sql(db)

    return Response(status_code=204)
