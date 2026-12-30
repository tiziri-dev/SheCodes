"""API d'administration des comptes et des roles SheCodes."""

from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Path
from pydantic import (
    BaseModel, ConfigDict, Field, SecretStr, ValidationError,
    field_validator, model_validator,
)
from sqlalchemy import func, select
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Admin, Enseignant, Etudiant, Groupe, Indisponibilite, Promotion,
    ResponsableDepartement, RoleUtilisateur, Scolarite, Seance, Utilisateur,
)
from app.schemas.referentiels import IdentifiantPositif
from app.security import hash_password, require_role


router = APIRouter(prefix="/api/admin/utilisateurs", tags=["admin"])
autoriser_admin = require_role(RoleUtilisateur.admin)

# Chaque role correspond a une sous-classe SQLAlchemy et a sa propre table.
MODELES_ROLES = {
    RoleUtilisateur.admin: Admin,
    RoleUtilisateur.enseignant: Enseignant,
    RoleUtilisateur.etudiant: Etudiant,
    RoleUtilisateur.scolarite: Scolarite,
    RoleUtilisateur.responsable_departement: ResponsableDepartement,
}

Matricule = Annotated[str, Field(min_length=1, max_length=50)]
Nom = Annotated[str, Field(min_length=1, max_length=100)]
Email = Annotated[str, Field(max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
MotDePasse = Annotated[SecretStr, Field(min_length=12, max_length=128)]


class UtilisateurAdminBase(BaseModel):
    """Schemas propres a l'administration, sans modifier schemas/auth.py."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    @field_validator("matricule", "nom", "prenom", "email", mode="before", check_fields=False)
    @classmethod
    def nettoyer_texte(cls, valeur):
        if isinstance(valeur, str):
            valeur = valeur.strip()
            if "\x00" in valeur:
                raise ValueError("Caractere interdit.")
        return valeur

    @field_validator("email", mode="before", check_fields=False)
    @classmethod
    def normaliser_email(cls, valeur):
        return valeur.strip().lower() if isinstance(valeur, str) else valeur


class UtilisateurAdminCreate(UtilisateurAdminBase):
    matricule: Matricule
    nom: Nom
    prenom: Nom
    email: Email
    mot_de_passe: MotDePasse
    role: RoleUtilisateur
    actif: bool = Field(default=True, strict=True)
    groupe_id: IdentifiantPositif | None = None


class UtilisateurAdminUpdate(UtilisateurAdminBase):
    """PUT administratif : ne modifier que les champs transmis."""

    matricule: Matricule | None = None
    nom: Nom | None = None
    prenom: Nom | None = None
    email: Email | None = None
    mot_de_passe: MotDePasse | None = None
    role: RoleUtilisateur | None = None
    actif: bool | None = Field(default=None, strict=True)
    groupe_id: IdentifiantPositif | None = None

    @model_validator(mode="after")
    def verifier_modification(self):
        if not self.model_fields_set:
            raise ValueError("Au moins un champ doit etre modifie.")
        for champ in self.model_fields_set - {"groupe_id"}:
            if getattr(self, champ) is None:
                raise ValueError(f"Le champ {champ} ne peut pas etre nul.")
        return self


class UtilisateurAdminRead(BaseModel):
    """Informations administratives, sans mot de passe ni hash."""

    id: IdentifiantPositif
    matricule: str
    nom: str
    prenom: str
    email: str
    role: RoleUtilisateur
    actif: bool
    groupe_id: IdentifiantPositif | None = None


def _lire(utilisateur):
    return UtilisateurAdminRead(
        id=utilisateur.id,
        matricule=utilisateur.matricule,
        nom=utilisateur.nom,
        prenom=utilisateur.prenom,
        email=utilisateur.email,
        role=utilisateur.role,
        actif=utilisateur.actif,
        groupe_id=getattr(utilisateur, "groupe_id", None),
    )


def _valider(schema, donnees):
    # Validation manuelle pour ne jamais faire figurer un mot de passe
    # transmis dans les details d'erreur HTTP.
    try:
        return schema.model_validate(donnees).model_dump(exclude_unset=True)
    except ValidationError as erreur:
        raise HTTPException(
            status_code=422,
            detail=erreur.errors(include_input=False, include_context=False, include_url=False),
        ) from None


def _verrouiller_administration(db, utilisateur):
    # Meme ordre de verrouillage que les ecritures du planning.
    db.scalars(select(Promotion.id).order_by(Promotion.id).with_for_update()).all()
    table = Utilisateur.__table__
    db.scalars(select(table.c.id).where(
        table.c.role == RoleUtilisateur.admin
    ).order_by(table.c.id).with_for_update()).all()

    # Recontroler l'administrateur apres verrouillage, sans objet ORM perime.
    etat = db.execute(select(table.c.role, table.c.actif).where(
        table.c.id == utilisateur.id
    )).one_or_none()
    if etat is None or etat.role != RoleUtilisateur.admin or not etat.actif:
        raise HTTPException(status_code=403, detail="Compte administrateur non autorise.")


def _obtenir_utilisateur(db, identifiant, *, verrouiller=False):
    requete = select(Utilisateur).where(Utilisateur.id == identifiant)
    if verrouiller:
        requete = requete.with_for_update().execution_options(populate_existing=True)
    objet = db.scalar(requete)
    if objet is None:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable.")
    return objet


def _verifier_identifiants(db, valeurs, identifiant=None):
    for champ in ("matricule", "email"):
        if champ not in valeurs:
            continue
        colonne = getattr(Utilisateur, champ)
        condition = (
            func.lower(colonne) == valeurs[champ].lower()
            if champ == "email" else colonne == valeurs[champ]
        )
        requete = select(Utilisateur.id).where(condition)
        if identifiant is not None:
            requete = requete.where(Utilisateur.id != identifiant)
        if db.scalar(requete.limit(1)) is not None:
            raise HTTPException(status_code=409, detail=f"{champ} deja utilise.")


def _verifier_groupe(db, role, groupe_id):
    if groupe_id is None:
        return
    if role != RoleUtilisateur.etudiant:
        raise HTTPException(status_code=422, detail="Seul un etudiant peut appartenir a un groupe.")
    if db.get(Groupe, groupe_id) is None:
        raise HTTPException(status_code=422, detail="Groupe inexistant.")


def _hacher_mot_de_passe(valeurs):
    if "mot_de_passe" in valeurs:
        mot_de_passe = valeurs.pop("mot_de_passe")
        valeurs["mot_de_passe_hash"] = hash_password(mot_de_passe.get_secret_value())


def _erreur_sql(db):
    db.rollback()
    raise HTTPException(
        status_code=409, detail="Doublon ou contrainte de base de donnees non respectee."
    ) from None


def _changer_role(db, objet, nouveau_role, valeurs):
    ancien_role = objet.role
    ancien_modele = MODELES_ROLES[ancien_role]
    nouveau_modele = MODELES_ROLES[nouveau_role]
    identifiant = objet.id

    # Verrouiller la ligne de sous-type avant de supprimer son association.
    table_ancienne = ancien_modele.__table__
    if db.scalar(select(table_ancienne.c.id).where(
        table_ancienne.c.id == identifiant
    ).with_for_update()) is None:
        raise HTTPException(status_code=409, detail="Sous-type utilisateur incoherent.")

    if ancien_role == RoleUtilisateur.enseignant:
        affecte = db.scalar(select(Seance.id).where(
            Seance.enseignant_id == identifiant
        ).limit(1))
        indisponible = db.scalar(select(Indisponibilite.id).where(
            Indisponibilite.enseignant_id == identifiant
        ).limit(1))
        if affecte is not None or indisponible is not None:
            raise HTTPException(
                status_code=409,
                detail="Changement de role refuse : enseignant utilise dans le planning.",
            )

    # Changer seulement le discriminant role laisserait un sous-type
    # incompatible. Migrer les lignes en conservant l'id utilisateur.
    groupe_id = valeurs.pop("groupe_id", None)
    valeurs["role"] = nouveau_role
    db.expunge(objet)  # Ne pas garder l'ancienne classe dans le cache ORM.
    db.execute(table_ancienne.delete().where(table_ancienne.c.id == identifiant))
    sous_type = {"id": identifiant}
    if nouveau_role == RoleUtilisateur.etudiant:
        sous_type["groupe_id"] = groupe_id
    db.execute(nouveau_modele.__table__.insert().values(**sous_type))
    table_utilisateur = Utilisateur.__table__
    db.execute(table_utilisateur.update().where(
        table_utilisateur.c.id == identifiant
    ).values(**valeurs))
    db.flush()
    return db.get(Utilisateur, identifiant)


@router.get("", response_model=list[UtilisateurAdminRead])
def lister_utilisateurs(
    role: RoleUtilisateur | None = None,
    actif: bool | None = None,
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_admin),
):
    requete = select(Utilisateur)
    if role is not None:
        requete = requete.where(Utilisateur.role == role)
    if actif is not None:
        requete = requete.where(Utilisateur.actif == actif)
    return [_lire(u) for u in db.scalars(requete.order_by(Utilisateur.id)).all()]


@router.get("/{identifiant}", response_model=UtilisateurAdminRead)
def consulter_utilisateur(
    identifiant: int = Path(..., gt=0),
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_admin),
):
    return _lire(_obtenir_utilisateur(db, identifiant))


@router.post("", response_model=UtilisateurAdminRead, status_code=201)
def creer_utilisateur(
    donnees: dict = Body(...),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(autoriser_admin),
):
    valeurs = _valider(UtilisateurAdminCreate, donnees)
    _verrouiller_administration(db, utilisateur)
    _verifier_identifiants(db, valeurs)
    _verifier_groupe(db, valeurs["role"], valeurs.get("groupe_id"))
    if valeurs["role"] != RoleUtilisateur.etudiant:
        valeurs.pop("groupe_id", None)

    _hacher_mot_de_passe(valeurs)
    objet = MODELES_ROLES[valeurs["role"]](**valeurs)
    db.add(objet)
    try:
        db.flush()
        resultat = _lire(objet)
        db.commit()
        return resultat
    except (IntegrityError, DataError):
        _erreur_sql(db)


@router.put("/{identifiant}", response_model=UtilisateurAdminRead)
def modifier_utilisateur(
    identifiant: int = Path(..., gt=0),
    donnees: dict = Body(...),
    db: Session = Depends(get_db),
    utilisateur: Utilisateur = Depends(autoriser_admin),
):
    valeurs = _valider(UtilisateurAdminUpdate, donnees)
    _verrouiller_administration(db, utilisateur)
    objet = _obtenir_utilisateur(db, identifiant, verrouiller=True)
    nouveau_role = valeurs.get("role", objet.role)

    # Aucun administrateur ne peut se retirer lui-meme ses droits.
    if identifiant == utilisateur.id and (
        nouveau_role != RoleUtilisateur.admin or valeurs.get("actif") is False
    ):
        raise HTTPException(status_code=409, detail="Modification de ses propres droits interdite.")

    # Activation d'un compte importe : le mot de passe aleatoire doit
    # etre remplace par un mot de passe connu du titulaire.
    if not objet.actif and valeurs.get("actif") is True and "mot_de_passe" not in valeurs:
        raise HTTPException(status_code=422, detail="Un nouveau mot de passe est requis pour activer.")

    _verifier_identifiants(db, valeurs, identifiant)
    _verifier_groupe(db, nouveau_role, valeurs.get("groupe_id"))
    if nouveau_role != RoleUtilisateur.etudiant and "groupe_id" in valeurs:
        valeurs.pop("groupe_id")

    _hacher_mot_de_passe(valeurs)
    try:
        if nouveau_role != objet.role:
            objet = _changer_role(db, objet, nouveau_role, valeurs)
        else:
            valeurs.pop("role", None)
            for champ, valeur in valeurs.items():
                setattr(objet, champ, valeur)
        db.flush()
        resultat = _lire(objet)
        db.commit()
        return resultat
    except (IntegrityError, DataError):
        _erreur_sql(db)
