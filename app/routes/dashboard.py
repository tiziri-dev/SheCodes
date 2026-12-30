"""API des statistiques et indicateurs du tableau de bord SheCodes."""

from collections import defaultdict
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Creneau, Groupe, Indisponibilite, Module, RoleUtilisateur, Salle,
    Seance, Section, StatutSeance, StatutVersion, Utilisateur,
    VersionEmploiDuTemps,
)
from app.security import require_role
from app.services.conflits import JOURS, detecter_conflits
from app.services.dashboard import calculer_statistiques


router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])
autoriser_gestion = require_role(
    RoleUtilisateur.admin,
    RoleUtilisateur.scolarite,
    RoleUtilisateur.responsable_departement,
)


def _dictionnaire(objet, champs):
    return {champ: getattr(objet, champ) for champ in champs}


def _compter_seances_en_conflit(db, debut, fin, version):
    """Compte les seances touchees, via le detecteur metier existant.

    Le perimetre reprend celui de calculer_statistiques : version choisie
    et versions publiees des autres promotions, ou tous les EDT publies.
    Une seance est comptee une seule fois, meme avec plusieurs alertes.
    """
    salles = {
        s.id: _dictionnaire(s, ("capacite", "type_salle"))
        for s in db.scalars(select(Salle))
    }
    groupes = {
        g.id: _dictionnaire(g, ("section_id", "effectif"))
        for g in db.scalars(select(Groupe))
    }
    sections = {
        s.id: {"effectif": s.effectif}
        for s in db.scalars(select(Section))
    }
    creneaux = {
        c.id: _dictionnaire(c, ("jour_semaine", "heure_debut", "heure_fin"))
        for c in db.scalars(select(Creneau))
    }
    types_modules = {
        m.id: m.type_salle_requis for m in db.scalars(select(Module))
    }

    requete = (
        select(Seance)
        .join(VersionEmploiDuTemps, Seance.version_id == VersionEmploiDuTemps.id)
        .where(
            Seance.date_seance >= debut,
            Seance.date_seance <= fin,
            Seance.statut != StatutSeance.annulee,
        )
    )
    if version is None:
        requete = requete.where(VersionEmploiDuTemps.statut == StatutVersion.publiee)
    else:
        requete = requete.where(or_(
            Seance.version_id == version.id,
            and_(
                VersionEmploiDuTemps.statut == StatutVersion.publiee,
                VersionEmploiDuTemps.promotion_id != version.promotion_id,
            ),
        ))

    # Comparer seulement les seances du meme jour.
    par_jour = defaultdict(list)
    champs = (
        "id", "module_id", "enseignant_id", "salle_id", "groupe_id",
        "section_id", "creneau_id", "date_seance", "statut",
    )
    for seance in db.scalars(requete):
        creneau = creneaux.get(seance.creneau_id)
        if creneau is None or creneau["jour_semaine"].strip().lower() != JOURS[
            seance.date_seance.weekday()
        ]:
            # Ces anomalies figurent deja dans nombre_seances_incompletes.
            continue
        par_jour[seance.date_seance].append(_dictionnaire(seance, champs))

    requete_indisponibilites = select(Indisponibilite).where(
        Indisponibilite.date_debut <= fin,
        Indisponibilite.date_fin >= debut,
    )
    indisponibilites = defaultdict(list)
    champs_indisponibilite = ("enseignant_id", "creneau_id", "date_debut", "date_fin")
    for indisponibilite in db.scalars(requete_indisponibilites):
        indisponibilites[indisponibilite.enseignant_id].append(
            _dictionnaire(indisponibilite, champs_indisponibilite)
        )

    nombre = 0
    for seances in par_jour.values():
        for seance in seances:
            conflits = detecter_conflits(
                seances,
                seance,
                salles=salles,
                groupes=groupes,
                sections=sections,
                creneaux=creneaux,
                indisponibilites=indisponibilites[seance["enseignant_id"]],
            )
            salle = salles.get(seance["salle_id"])
            type_requis = types_modules.get(seance["module_id"])
            type_incompatible = (
                salle is not None and type_requis is not None
                and salle["type_salle"] != type_requis
            )
            if conflits or type_incompatible:
                nombre += 1

    return nombre


# L'URL principale correspond aux templates adaptes.
# Le second chemin conserve le nom de route de la charte.
@router.get("")
@router.get("/statistiques")
def obtenir_statistiques(
    date_debut: date | None = None,
    date_fin: date | None = None,
    version_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    _utilisateur: Utilisateur = Depends(autoriser_gestion),
):
    version = None
    if version_id is not None:
        version = db.get(VersionEmploiDuTemps, version_id)
        if version is None:
            raise HTTPException(status_code=404, detail="Version introuvable.")
        if version.statut == StatutVersion.archivee:
            raise HTTPException(status_code=409, detail="Version archivee.")

    try:
        statistiques = calculer_statistiques(
            db, date_debut=date_debut, date_fin=date_fin, version_id=version_id
        )
    except ValueError as erreur:
        raise HTTPException(status_code=422, detail=str(erreur)) from None

    # Reprendre la periode effectivement calculee par le service,
    # y compris lorsque les dates n'ont pas ete envoyees.
    debut = date.fromisoformat(statistiques["date_debut"])
    fin = date.fromisoformat(statistiques["date_fin"])
    nombre = _compter_seances_en_conflit(db, debut, fin, version)

    # Compatibilite avec le KPI du template dashboard.html.
    statistiques["nombre_conflits"] = nombre
    statistiques["nombre_seances_en_conflit"] = nombre
    return statistiques
