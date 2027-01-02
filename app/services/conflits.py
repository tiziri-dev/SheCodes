"""Vérification des conflits et suggestions de créneaux pour SheCodes."""

from collections.abc import Iterable, Mapping
from datetime import date, time, timedelta

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.models import (
    Creneau,
    Enseignant,
    Groupe,
    Indisponibilite,
    Salle,
    Seance,
    Section,
    StatutSeance,
    StatutVersion,
    VersionEmploiDuTemps,
)

JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
CHAMPS_SEANCE = (
    "id", "version_id", "module_id", "enseignant_id", "salle_id",
    "groupe_id", "section_id", "creneau_id", "date_seance", "statut",
)


def _meme_ressource(premiere, seconde, champ):
    valeur = premiere.get(champ)
    return valeur is not None and valeur == seconde.get(champ)


def _convertir_heure(valeur):
    return time.fromisoformat(valeur) if isinstance(valeur, str) else valeur


def _convertir_date(valeur):
    return date.fromisoformat(valeur) if isinstance(valeur, str) else valeur


def _meme_creneau(premiere, seconde, creneaux):
    date_premiere = _convertir_date(premiere.get("date_seance"))
    date_seconde = _convertir_date(seconde.get("date_seance"))
    if date_premiere is not None and date_seconde is not None:
        if date_premiere != date_seconde:
            return False

    if _meme_ressource(premiere, seconde, "creneau_id"):
        return True

    if creneaux is None:
        return False
    premier = creneaux.get(premiere.get("creneau_id"))
    second = creneaux.get(seconde.get("creneau_id"))
    if premier is None or second is None:
        return False

    jour_premier = premier.get("jour_semaine")
    jour_second = second.get("jour_semaine")
    if jour_premier and jour_second:
        if jour_premier.lower().strip() != jour_second.lower().strip():
            return False

    debut_premier = _convertir_heure(premier.get("heure_debut"))
    fin_premier = _convertir_heure(premier.get("heure_fin"))
    debut_second = _convertir_heure(second.get("heure_debut"))
    fin_second = _convertir_heure(second.get("heure_fin"))

    if None in (debut_premier, fin_premier, debut_second, fin_second):
        return False
    return debut_premier < fin_second and debut_second < fin_premier


def _obtenir_section(seance, groupes):
    groupe_id = seance.get("groupe_id")
    if groupe_id is not None and groupes is not None:
        section_id = groupes.get(groupe_id, {}).get("section_id")
        if section_id is not None:
            return section_id
    return seance.get("section_id")


def _memes_etudiants(premiere, seconde, groupes):
    groupe_premier = premiere.get("groupe_id")
    groupe_second = seconde.get("groupe_id")
    if groupe_premier is not None and groupe_second is not None:
        return groupe_premier == groupe_second

    section_premiere = _obtenir_section(premiere, groupes)
    section_seconde = _obtenir_section(seconde, groupes)
    return section_premiere is not None and section_premiere == section_seconde


def detecter_conflits(
    seances: Iterable[Mapping],
    nouvelle_seance: Mapping,
    salles: Mapping | None = None,
    groupes: Mapping | None = None,
    *,
    sections: Mapping | None = None,
    creneaux: Mapping | None = None,
    indisponibilites: Iterable[Mapping] = (),
) -> list[str]:
    """Applique les cinq règles métier pour détecter les conflits d'une séance avec les autres."""
    if nouvelle_seance.get("statut") == StatutSeance.annulee:
        return []

    conflits = []
    identifiant = nouvelle_seance.get("id")
    for seance in seances:
        if seance is nouvelle_seance:
            continue
        if identifiant is not None and seance.get("id") == identifiant:
            continue
        if seance.get("statut") == StatutSeance.annulee:
            continue
        if not _meme_creneau(seance, nouvelle_seance, creneaux):
            continue

        if _meme_ressource(seance, nouvelle_seance, "enseignant_id"):
            conflits.append("Enseignant déjà occupé sur ce créneau.")
        if _meme_ressource(seance, nouvelle_seance, "salle_id"):
            conflits.append("Salle déjà occupée sur ce créneau.")
        if _memes_etudiants(seance, nouvelle_seance, groupes):
            conflits.append("Groupe ou section déjà en cours sur ce créneau.")

    if salles is not None:
        capacite = salles.get(nouvelle_seance.get("salle_id"), {}).get("capacite")
        effectif = None
        groupe_id = nouvelle_seance.get("groupe_id")
        if groupe_id is not None and groupes is not None:
            effectif = groupes.get(groupe_id, {}).get("effectif")
        elif groupe_id is None and sections is not None:
            section_id = nouvelle_seance.get("section_id")
            effectif = sections.get(section_id, {}).get("effectif")
        if capacite is not None and effectif is not None and effectif > capacite:
            conflits.append(
                f"Capacité de la salle insuffisante : {capacite} places "
                f"pour {effectif} étudiants."
            )

    date_seance = _convertir_date(nouvelle_seance.get("date_seance"))
    for indisponibilite in indisponibilites:
        if not _meme_ressource(indisponibilite, nouvelle_seance, "enseignant_id"):
            continue
        date_debut = _convertir_date(indisponibilite.get("date_debut"))
        date_fin = _convertir_date(indisponibilite.get("date_fin"))
        if None in (date_seance, date_debut, date_fin):
            continue
        if not date_debut <= date_seance <= date_fin:
            continue

        # Sans créneau précis, l'indisponibilité couvre la journée entière.
        if indisponibilite.get("creneau_id") is None or _meme_creneau(
            indisponibilite, nouvelle_seance, creneaux
        ):
            conflits.append("Enseignant indisponible sur ce créneau.")

    return list(dict.fromkeys(conflits))


def _vers_dictionnaire(objet, champs):
    return {champ: getattr(objet, champ) for champ in champs}


def _charger_referentiels(db):
    salles = {
        salle.id: _vers_dictionnaire(salle, ("capacite", "numero", "bloc", "type_salle"))
        for salle in db.scalars(select(Salle))
    }
    groupes = {
        groupe.id: _vers_dictionnaire(groupe, ("section_id", "effectif"))
        for groupe in db.scalars(select(Groupe))
    }
    sections = {
        section.id: _vers_dictionnaire(section, ("effectif", "promotion_id"))
        for section in db.scalars(select(Section))
    }
    creneaux = {
        creneau.id: _vers_dictionnaire(
            creneau, ("jour_semaine", "heure_debut", "heure_fin")
        )
        for creneau in db.scalars(select(Creneau))
    }
    return dict(salles=salles, groupes=groupes, sections=sections, creneaux=creneaux)


def _charger_seances(db, date_seance, version):
    requete = (
        select(Seance)
        .join(VersionEmploiDuTemps)
        .where(
            Seance.date_seance == date_seance,
            Seance.statut != StatutSeance.annulee,
        )
    )

    # Pour un brouillon, comparer sa propre version et les versions
    # publiées des autres promotions, pas sa version publiée précédente.
    if version is None:
        requete = requete.where(VersionEmploiDuTemps.statut == StatutVersion.publiee)
    else:
        requete = requete.where(
            or_(
                Seance.version_id == version.id,
                and_(
                    VersionEmploiDuTemps.statut == StatutVersion.publiee,
                    VersionEmploiDuTemps.promotion_id != version.promotion_id,
                ),
            )
        )
    return [
        _vers_dictionnaire(seance, CHAMPS_SEANCE)
        for seance in db.scalars(requete)
    ]


def _charger_indisponibilites(db, enseignant_id, date_seance):
    if enseignant_id is None:
        return []
    requete = select(Indisponibilite).where(
        Indisponibilite.enseignant_id == enseignant_id,
        Indisponibilite.date_debut <= date_seance,
        Indisponibilite.date_fin >= date_seance,
    )
    # Selon la charte, une indisponibilité déclarée bloque la réservation.
    return [
        _vers_dictionnaire(
            indisponibilite, ("enseignant_id", "creneau_id", "date_debut", "date_fin")
        )
        for indisponibilite in db.scalars(requete)
    ]


def _obtenir_version(db, version_id):
    if version_id is None:
        return None
    version = db.get(VersionEmploiDuTemps, version_id)
    if version is None:
        raise ValueError("Version d'emploi du temps inexistante.")
    if version.statut == StatutVersion.archivee:
        raise ValueError("Une version archivée ne peut pas être planifiée.")
    return version


def _verifier_references(db, donnees, referentiels):
    """Distinguer une donnée invalide d'un véritable conflit métier."""
    for champ, nom in (
        ("salle_id", "salles"), ("groupe_id", "groupes"),
        ("section_id", "sections"), ("creneau_id", "creneaux"),
    ):
        identifiant = donnees.get(champ)
        if identifiant is not None and identifiant not in referentiels[nom]:
            raise ValueError(f"Référence inexistante : {champ}.")

    enseignant_id = donnees.get("enseignant_id")
    if enseignant_id is not None and db.get(Enseignant, enseignant_id) is None:
        raise ValueError("Enseignant inexistant.")

    groupe_id = donnees.get("groupe_id")
    section_id = donnees.get("section_id")
    if groupe_id is None and section_id is None:
        raise ValueError("Une séance doit concerner un groupe ou une section.")
    if groupe_id is not None and section_id is not None:
        if referentiels["groupes"][groupe_id]["section_id"] != section_id:
            raise ValueError("Le groupe n'appartient pas à cette section.")

    date_seance = donnees.get("date_seance")
    creneau_id = donnees.get("creneau_id")
    if not isinstance(date_seance, date) or creneau_id is None:
        raise ValueError("La date et le créneau de la séance sont obligatoires.")
    jour = referentiels["creneaux"][creneau_id]["jour_semaine"].strip().lower()
    if jour != JOURS[date_seance.weekday()]:
        raise ValueError("Le jour du créneau ne correspond pas à la date de séance.")


def verifier_conflits(db: Session, donnees_seance: Mapping, seance_id=None) -> list[str]:
    """Lit PostgreSQL et renvoie les conflits d'une création/modification.

    Les données de création sont un dictionnaire contenant la date, le
    créneau, la version et les identifiants des ressources. Pour une
    modification, seance_id permet de compléter les champs non transmis
    et d'exclure uniquement la séance modifiée.
    """
    donnees = {}
    if seance_id is not None:
        seance = db.get(Seance, seance_id)
        if seance is None:
            raise ValueError("Séance inexistante.")
        donnees.update(_vers_dictionnaire(seance, CHAMPS_SEANCE))
    donnees.update(donnees_seance)
    # Ne jamais exclure un identifiant arbitraire fourni dans le corps.
    donnees["id"] = seance_id
    donnees["date_seance"] = _convertir_date(donnees.get("date_seance"))

    referentiels = _charger_referentiels(db)
    _verifier_references(db, donnees, referentiels)
    version = _obtenir_version(db, donnees.get("version_id"))
    if version is None:
        raise ValueError("La version d'emploi du temps est obligatoire.")

    section_id = _obtenir_section(donnees, referentiels["groupes"])
    if referentiels["sections"][section_id]["promotion_id"] != version.promotion_id:
        raise ValueError("La séance ne concerne pas la promotion de cette version.")

    date_seance = donnees["date_seance"]
    return detecter_conflits(
        _charger_seances(db, date_seance, version),
        donnees,
        indisponibilites=_charger_indisponibilites(
            db, donnees.get("enseignant_id"), date_seance
        ),
        **referentiels,
    )


def suggerer_creneaux_libres(
    db: Session, groupe_id=None, enseignant_id=None, effectif=None, *,
    section_id=None, date_seance=None, version_id=None, type_salle=None,
) -> list[dict]:
    """Propose des couples date/créneau/salle, sans réserver de ressource.

    La recherche fonctionne pour un groupe ou une section entière.
    Sans date, elle couvre aujourd'hui et les six jours suivants.
    """
    if (groupe_id is None) == (section_id is None):
        raise ValueError("Sélectionnez un groupe ou une section, mais pas les deux.")

    referentiels = _charger_referentiels(db)

    if groupe_id is not None:
        groupe = referentiels["groupes"].get(groupe_id)
        if groupe is None:
            raise ValueError("Groupe inexistant.")
        section_cible_id = groupe["section_id"]
        effectif_requis = max(effectif or 0, groupe["effectif"])
        donnees_cible = {"groupe_id": groupe_id, "section_id": None}
        message_promotion = "Le groupe n'appartient pas à la promotion de cette version."
    else:
        section = referentiels["sections"].get(section_id)
        if section is None:
            raise ValueError("Section inexistante.")
        section_cible_id = section_id
        effectif_requis = max(effectif or 0, section["effectif"])
        donnees_cible = {"groupe_id": None, "section_id": section_id}
        message_promotion = "La section n'appartient pas à la promotion de cette version."

    if db.get(Enseignant, enseignant_id) is None:
        raise ValueError("Enseignant inexistant.")

    if not isinstance(effectif_requis, int) or effectif_requis <= 0:
        raise ValueError("L'effectif doit être un entier positif.")

    version = _obtenir_version(db, version_id)
    if version is not None:
        promotion_id = referentiels["sections"][section_cible_id]["promotion_id"]
        if promotion_id != version.promotion_id:
            raise ValueError(message_promotion)

    dates = (
        [_convertir_date(date_seance)] if date_seance is not None
        else [date.today() + timedelta(days=indice) for indice in range(7)]
    )

    propositions = []
    for jour in dates:
        seances = _charger_seances(db, jour, version)
        indisponibilites = _charger_indisponibilites(db, enseignant_id, jour)

        for creneau_id, creneau in referentiels["creneaux"].items():
            if creneau["jour_semaine"].strip().lower() != JOURS[jour.weekday()]:
                continue

            for salle_id, salle in referentiels["salles"].items():
                if salle["capacite"] < effectif_requis:
                    continue
                if type_salle is not None and salle["type_salle"] != type_salle:
                    continue

                donnees = dict(
                    date_seance=jour,
                    enseignant_id=enseignant_id,
                    salle_id=salle_id,
                    creneau_id=creneau_id,
                    **donnees_cible,
                )

                if not detecter_conflits(
                    seances,
                    donnees,
                    indisponibilites=indisponibilites,
                    **referentiels,
                ):
                    propositions.append({
                        "date_seance": jour.isoformat(),
                        "creneau_id": creneau_id,
                        "heure_debut": creneau["heure_debut"].isoformat(),
                        "heure_fin": creneau["heure_fin"].isoformat(),
                        "salle_id": salle_id,
                        "numero": salle["numero"],
                        "bloc": salle["bloc"],
                        "capacite": salle["capacite"],
                    })

    return sorted(
        propositions,
        key=lambda proposition: (
            proposition["date_seance"],
            proposition["heure_debut"],
            proposition["capacite"],
            proposition["salle_id"],
        ),
    )
