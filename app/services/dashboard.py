"""Statistiques du département calculées à partir des emplois du temps."""

from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    Creneau,
    Enseignant,
    Module,
    RealisationSeance,
    Salle,
    Seance,
    StatutSeance,
    StatutVersion,
    VersionEmploiDuTemps,
)

JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def _convertir_date(valeur):
    return date.fromisoformat(valeur) if isinstance(valeur, str) else valeur


def _obtenir_periode(date_debut, date_fin):
    debut = _convertir_date(date_debut)
    fin = _convertir_date(date_fin)
    if debut is None and fin is None:
        debut = date.today()
    if debut is None:
        debut = fin - timedelta(days=6)
    if fin is None:
        fin = debut + timedelta(days=6)
    if not isinstance(debut, date) or not isinstance(fin, date):
        raise ValueError("La période doit être composée de dates valides.")
    if fin < debut:
        raise ValueError("La date de fin doit être postérieure ou égale au début.")
    if (fin - debut).days >= 366:
        raise ValueError("La période ne peut pas dépasser 366 jours.")
    return debut, fin


def _charger_seances(db, debut, fin, version_id):
    requete = (
        select(Seance)
        .join(VersionEmploiDuTemps, Seance.version_id == VersionEmploiDuTemps.id)
        .where(
            Seance.date_seance >= debut,
            Seance.date_seance <= fin,
            Seance.statut != StatutSeance.annulee,
        )
    )

    if version_id is None:
        requete = requete.where(VersionEmploiDuTemps.statut == StatutVersion.publiee)
    else:
        version = db.get(VersionEmploiDuTemps, version_id)
        if version is None:
            raise ValueError("Version d'emploi du temps inexistante.")
        if version.statut == StatutVersion.archivee:
            raise ValueError("Une version archivée ne représente pas le planning actuel.")

        # Même périmètre que le détecteur : version choisie + emplois du
        # temps publiés des autres promotions, sans compter l'ancienne version.
        requete = requete.where(or_(
            Seance.version_id == version.id,
            and_(
                VersionEmploiDuTemps.statut == StatutVersion.publiee,
                VersionEmploiDuTemps.promotion_id != version.promotion_id,
            ),
        ))

    return db.scalars(requete).all()


def _secondes(horaire):
    return horaire.hour * 3600 + horaire.minute * 60 + horaire.second + horaire.microsecond / 1e6


def _intervalle(creneau):
    return _secondes(creneau.heure_debut), _secondes(creneau.heure_fin)


def _duree_union(intervalles):
    """Durée des intervalles fusionnés : aucun chevauchement compté deux fois."""
    intervalles = sorted(intervalles)
    if not intervalles:
        return 0

    debut, fin = intervalles[0]
    total = 0
    for prochain_debut, prochaine_fin in intervalles[1:]:
        if prochain_debut <= fin:
            fin = max(fin, prochaine_fin)
        else:
            total += fin - debut
            debut, fin = prochain_debut, prochaine_fin
    return total + fin - debut


def _heures(secondes):
    return round(secondes / 3600, 2)


def _chevauchement(premier, second):
    return premier[0] < second[1] and second[0] < premier[1]


def calculer_statistiques(
    db: Session,
    date_debut: date | None = None,
    date_fin: date | None = None,
    version_id: int | None = None,
) -> dict:
    """Calcule occupation, charge, volumes planifiés et créneaux de salles libres.

    La période par défaut est aujourd'hui et les six jours suivants.
    Sans version_id, seules les versions publiées sont prises en compte.
    Le taux d'occupation est fondé sur les heures des créneaux définis,
    et non sur les 24 heures de la journée.
    """
    debut, fin = _obtenir_periode(date_debut, date_fin)
    db.flush()
    seances = _charger_seances(db, debut, fin, version_id)
    salles = db.scalars(select(Salle).order_by(Salle.bloc, Salle.numero)).all()
    enseignants = db.scalars(
        select(Enseignant).order_by(Enseignant.nom, Enseignant.prenom)
    ).all()
    modules = db.scalars(select(Module).order_by(Module.code)).all()
    creneaux = db.scalars(
        select(Creneau).order_by(Creneau.heure_debut, Creneau.heure_fin, Creneau.id)
    ).all()

    creneaux_par_id = {creneau.id: creneau for creneau in creneaux}
    creneaux_par_jour = defaultdict(list)
    for creneau in creneaux:
        creneaux_par_jour[creneau.jour_semaine.strip().lower()].append(creneau)

    occupations = defaultdict(list)
    horaires_enseignants = defaultdict(list)
    heures_modules = defaultdict(float)
    compte_enseignants = defaultdict(int)
    compte_modules = defaultdict(int)
    compte_salles = defaultdict(int)
    seances_incompletes = 0

    for seance in seances:
        creneau = creneaux_par_id.get(seance.creneau_id)
        jour = seance.date_seance

        # Signaler les séances incomplètes. Les ressources déjà affectées
        # restent comptabilisées si leur créneau est cohérent.
        if (
            creneau is None
            or creneau.jour_semaine.strip().lower() != JOURS[jour.weekday()]
            or seance.enseignant_id is None
            or seance.salle_id is None
        ):
            seances_incompletes += 1

        if creneau is None or creneau.jour_semaine.strip().lower() != JOURS[jour.weekday()]:
            continue
        intervalle = _intervalle(creneau)

        if seance.salle_id is not None:
            occupations[(seance.salle_id, jour)].append(intervalle)
            compte_salles[seance.salle_id] += 1
        if seance.enseignant_id is not None:
            horaires_enseignants[(seance.enseignant_id, jour)].append(intervalle)
            compte_enseignants[seance.enseignant_id] += 1

        heures_modules[seance.module_id] += intervalle[1] - intervalle[0]
        compte_modules[seance.module_id] += 1

    jours = [debut + timedelta(days=indice) for indice in range((fin - debut).days + 1)]
    secondes_ouverture = sum(
        _duree_union([_intervalle(creneau) for creneau in creneaux_par_jour[JOURS[jour.weekday()]]])
        for jour in jours
    )

    statistiques_salles = []
    total_occupation = 0
    for salle in salles:
        secondes_occupees = sum(
            _duree_union(occupations[(salle.id, jour)]) for jour in jours
        )
        total_occupation += secondes_occupees
        statistiques_salles.append({
            "salle_id": salle.id,
            "numero": salle.numero,
            "bloc": salle.bloc,
            "capacite": salle.capacite,
            "nombre_seances": compte_salles[salle.id],
            "heures_disponibles": _heures(secondes_ouverture),
            "heures_occupees": _heures(secondes_occupees),
            "taux_occupation": (
                round(secondes_occupees / secondes_ouverture * 100, 2)
                if secondes_ouverture else None
            ),
        })

    statistiques_enseignants = []
    for enseignant in enseignants:
        secondes_planifiees = sum(
            _duree_union(horaires_enseignants[(enseignant.id, jour)]) for jour in jours
        )
        statistiques_enseignants.append({
            "enseignant_id": enseignant.id,
            "nom": enseignant.nom,
            "prenom": enseignant.prenom,
            "nombre_seances": compte_enseignants[enseignant.id],
            "heures_planifiees": _heures(secondes_planifiees),
            "charge_horaire_max": enseignant.charge_horaire_max,
        })

    secondes_realisees = dict(db.execute(
        select(
            RealisationSeance.module_id,
            func.sum(RealisationSeance.duree_secondes),
        )
        .where(
            RealisationSeance.date_seance >= debut,
            RealisationSeance.date_seance <= fin,
        )
        .group_by(RealisationSeance.module_id)
    ).all())

    statistiques_modules = [{
        "module_id": module.id,
        "code": module.code,
        "intitule": module.intitule,
        "nombre_seances": compte_modules[module.id],
        "volume_horaire_prevu": module.volume_horaire_prevu,
        "heures_planifiees": _heures(heures_modules[module.id]),
        "heures_realisees": _heures(secondes_realisees.get(module.id, 0)),
    } for module in modules]

    # Une salle est libre uniquement si aucun de ses créneaux occupés
    # ne chevauche le créneau demandé. Il ne s'agit pas des disponibilités
    # d'un enseignant ou d'un groupe, gérées par conflits.py.
    creneaux_libres = []
    for jour in jours:
        for creneau in creneaux_par_jour[JOURS[jour.weekday()]]:
            intervalle = _intervalle(creneau)
            salles_libres = [
                salle.id for salle in salles
                if not any(
                    _chevauchement(intervalle, occupe)
                    for occupe in occupations[(salle.id, jour)]
                )
            ]
            if salles_libres:
                creneaux_libres.append({
                    "date_seance": jour.isoformat(),
                    "creneau_id": creneau.id,
                    "heure_debut": creneau.heure_debut.isoformat(),
                    "heure_fin": creneau.heure_fin.isoformat(),
                    "salle_ids": salles_libres,
                    "nombre_salles_libres": len(salles_libres),
                })

    total_secondes_disponibles = secondes_ouverture * len(salles)

    return {
        "date_debut": debut.isoformat(),
        "date_fin": fin.isoformat(),
        "version_id": version_id,
        "nombre_seances": len(seances),
        "nombre_seances_incompletes": seances_incompletes,
        "nombre_salles": len(salles),
        "nombre_enseignants": len(enseignants),
        "nombre_modules": len(modules),
        "heures_salles_disponibles": _heures(total_secondes_disponibles),
        "heures_salles_occupees": _heures(total_occupation),
        "taux_occupation_global": (
            round(total_occupation / total_secondes_disponibles * 100, 2)
            if total_secondes_disponibles else None
        ),
        "occupation_salles": statistiques_salles,
        "charge_enseignants": statistiques_enseignants,
        "volumes_modules": statistiques_modules,
        "creneaux_libres": creneaux_libres,
    }
