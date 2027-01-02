"""Création et consultation des notifications métier de SheCodes."""

from collections import defaultdict
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Creneau,
    Enseignant,
    Etudiant,
    Groupe,
    Module,
    Notification,
    Salle,
    Seance,
    Section,
    StatutSeance,
    StatutVersion,
    TypeEvenement,
    TypeSeance,
    Utilisateur,
    VersionEmploiDuTemps,
)


def generer_notifications(
    db: Session,
    type_evenement: TypeEvenement | str,
    cible_ids: Iterable[int],
    message: str,
    *,
    seance_id: int | None = None,
) -> list[Notification]:
    """Crée une notification non lue par utilisateur actif et par événement.

    Le service appelant décide de déclencher l'événement après une action
    métier réelle. Il reste responsable du commit ou du rollback.
    """
    try:
        evenement = TypeEvenement(type_evenement)
    except (TypeError, ValueError):
        raise ValueError("Type d'événement de notification invalide.") from None

    if not isinstance(message, str) or not message.strip():
        raise ValueError("Le message de notification ne peut pas être vide.")

    identifiants = list(cible_ids)
    if any(
    not isinstance(identifiant, int)
    or isinstance(identifiant, bool)
    or identifiant <= 0
    for identifiant in identifiants
    ):
        raise ValueError("Les identifiants des destinataires doivent être positifs.")

    # Une personne ciblée plusieurs fois reçoit une seule notification.
    identifiants = list(dict.fromkeys(identifiants))
    if not identifiants:
        return []

    if seance_id is not None and db.get(Seance, seance_id) is None:
        raise ValueError("La séance associée à la notification n'existe pas.")

    utilisateurs = dict(db.execute(
        select(Utilisateur.id, Utilisateur.actif)
        .where(Utilisateur.id.in_(identifiants))
    ).all())
    if set(identifiants) - utilisateurs.keys():
        raise ValueError("Un ou plusieurs destinataires n'existent pas.")

    notifications = [
        Notification(
            destinataire_id=identifiant,
            seance_id=seance_id,
            type_evenement=evenement,
            message=message.strip(),
            lue=False,
        )
        for identifiant in identifiants
        if utilisateurs[identifiant]
    ]

    db.add_all(notifications)
    db.flush()
    return notifications


def obtenir_destinataires_seance(db: Session, seance: Seance) -> list[int]:
    """Retourne l'enseignant et les étudiants actifs concernés par une séance."""
    destinataires = set()
    if seance.enseignant_id is not None:
        enseignant = db.get(Enseignant, seance.enseignant_id)
        if enseignant is not None and enseignant.actif:
            destinataires.add(enseignant.id)

    requete = select(Etudiant.id).where(Etudiant.actif.is_(True))
    if seance.groupe_id is not None:
        # Un TD/TP de groupe ne concerne pas les autres groupes.
        requete = requete.where(Etudiant.groupe_id == seance.groupe_id)
    elif seance.section_id is not None:
        # Un cours de section concerne tous les groupes de cette section.
        requete = requete.join(Groupe, Etudiant.groupe_id == Groupe.id).where(
            Groupe.section_id == seance.section_id
        )
    else:
        return sorted(destinataires)

    destinataires.update(db.scalars(requete).all())
    return sorted(destinataires)


def obtenir_destinataires_version(db: Session, version_id: int) -> list[int]:
    """Retourne les étudiants de la promotion et ses enseignants planifiés."""
    version = db.get(VersionEmploiDuTemps, version_id)
    if version is None:
        raise ValueError("Version d'emploi du temps inexistante.")

    etudiants = db.scalars(
        select(Etudiant.id)
        .join(Groupe, Etudiant.groupe_id == Groupe.id)
        .join(Section, Groupe.section_id == Section.id)
        .where(
            Section.promotion_id == version.promotion_id,
            Etudiant.actif.is_(True),
        )
    ).all()
    enseignants = db.scalars(
        select(Enseignant.id)
        .join(Seance, Seance.enseignant_id == Enseignant.id)
        .where(
            Seance.version_id == version_id,
            Seance.statut != StatutSeance.annulee,
            Enseignant.actif.is_(True),
        )
    ).all()
    return sorted(set(etudiants) | set(enseignants))


def lister_notifications(
    db: Session, destinataire_id: int, *, non_lues_uniquement: bool = False
) -> list[Notification]:
    """Liste les notifications du destinataire, de la plus récente à la plus ancienne."""
    requete = select(Notification).where(
        Notification.destinataire_id == destinataire_id
    )
    if non_lues_uniquement:
        requete = requete.where(Notification.lue.is_(False))

    return list(db.scalars(
        requete.order_by(Notification.date_envoi.desc(), Notification.id.desc())
    ).all())


def marquer_notification_lue(
    db: Session, notification_id: int, destinataire_id: int
) -> Notification | None:
    """Marque comme lue uniquement une notification du destinataire."""
    notification = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.destinataire_id == destinataire_id,
        )
    )
    if notification is None:
        return None

    notification.lue = True
    db.flush()
    return notification

def _cle_pedagogique(seance: Seance) -> tuple:
    """Identifie le module, la cible et le type de séance, hors horaire."""
    cible = ("groupe", seance.groupe_id) if seance.groupe_id is not None else (
        "section", seance.section_id
    )
    return seance.module_id, cible, seance.type_seance


def _signature_seance(seance: Seance) -> tuple:
    """Identifie une séance inchangée même si la copie possède un nouvel ID."""
    return (
        _cle_pedagogique(seance), seance.date_seance, seance.creneau_id,
        seance.salle_id, seance.enseignant_id,
    )


def _regrouper_seances(seances: list[Seance], cle) -> dict:
    groupes = defaultdict(list)
    for seance in seances:
        groupes[cle(seance)].append(seance)
    return groupes


def _retirer_identiques(
    anciennes: list[Seance], nouvelles: list[Seance]
) -> tuple[list[Seance], list[Seance]]:
    """Neutralise les occurrences déjà présentes, en conservant la multiplicité."""
    par_signature = _regrouper_seances(nouvelles, _signature_seance)
    anciennes_restantes = []
    ids_utilises = set()
    for ancienne in anciennes:
        candidates = par_signature.get(_signature_seance(ancienne), [])
        if candidates:
            ids_utilises.add(candidates.pop().id)
        else:
            anciennes_restantes.append(ancienne)
    return anciennes_restantes, [s for s in nouvelles if s.id not in ids_utilises]


def _apparier_seances(
    anciennes: list[Seance], nouvelles: list[Seance], cle
) -> tuple[list[tuple[Seance, Seance]], list[Seance], list[Seance]]:
    """Ne rapproche que les paires uniques pour éviter les fausses correspondances."""
    anciennes_par_cle = _regrouper_seances(anciennes, cle)
    nouvelles_par_cle = _regrouper_seances(nouvelles, cle)
    paires = []
    anciens_ids, nouveaux_ids = set(), set()
    for identite, liste in anciennes_par_cle.items():
        candidates = nouvelles_par_cle.get(identite, [])
        if len(liste) == len(candidates) == 1:
            ancienne, nouvelle = liste[0], candidates[0]
            paires.append((ancienne, nouvelle))
            anciens_ids.add(ancienne.id)
            nouveaux_ids.add(nouvelle.id)
    return (
        paires,
        [s for s in anciennes if s.id not in anciens_ids],
        [s for s in nouvelles if s.id not in nouveaux_ids],
    )


def _libelle_seance(db: Session, seance: Seance) -> str:
    module = db.get(Module, seance.module_id)
    return module.intitule if module else f"Module {seance.module_id}"


def _horaire_seance(db: Session, seance: Seance) -> str:
    jour = seance.date_seance.strftime("%d/%m/%Y")
    creneau = db.get(Creneau, seance.creneau_id) if seance.creneau_id else None
    if creneau is None:
        return jour
    return (
        f"{jour} de {creneau.heure_debut.strftime('%H:%M')} "
        f"à {creneau.heure_fin.strftime('%H:%M')}"
    )


def _libelle_salle(db: Session, seance: Seance) -> str:
    salle = db.get(Salle, seance.salle_id) if seance.salle_id else None
    return f"{salle.bloc} / {salle.numero}" if salle else "non affectée"


def notifier_changements_version(
    db: Session, ancienne_version_id: int | None, nouvelle_version_id: int,
) -> list[Notification]:
    """Détecte les changements rendus publics lors d'une publication.

    Les copies de séances n'ont pas de lien de filiation en base. On retire
    d'abord les occurrences inchangées, puis on rapproche uniquement les
    correspondances uniques. Les cas ambigus relèvent de la notification
    générale de publication : on ne devine pas une annulation ou un déplacement.
    Le service de publication reste responsable de la transaction.
    """
    ancienne = db.get(VersionEmploiDuTemps, ancienne_version_id) if ancienne_version_id else None
    nouvelle = db.get(VersionEmploiDuTemps, nouvelle_version_id)
    if nouvelle is None or nouvelle.statut != StatutVersion.publiee:
        raise ValueError("La nouvelle version doit être publiée.")
    if ancienne_version_id is not None and ancienne is None:
        raise ValueError("Version précédente inexistante.")
    if ancienne is not None and (
        ancienne.id == nouvelle.id
        or ancienne.promotion_id != nouvelle.promotion_id
        or ancienne.statut != StatutVersion.archivee
    ):
        raise ValueError("La version précédente doit être archivée et de la même promotion.")

    anciennes = list(db.scalars(select(Seance).where(
        Seance.version_id == ancienne.id
    ).order_by(Seance.id))) if ancienne is not None else []
    nouvelles = list(db.scalars(select(Seance).where(
        Seance.version_id == nouvelle.id
    ).order_by(Seance.id)))

    anciennes_actives = [s for s in anciennes if s.statut != StatutSeance.annulee]
    nouvelles_actives = [s for s in nouvelles if s.statut != StatutSeance.annulee]
    anciennes_annulees = [s for s in anciennes if s.statut == StatutSeance.annulee]
    nouvelles_annulees = [s for s in nouvelles if s.statut == StatutSeance.annulee]

    # Éviter de notifier de nouveau les séances identiques et les anciennes annulations.
    anciennes_actives, nouvelles_actives = _retirer_identiques(
        anciennes_actives, nouvelles_actives
    )
    _, nouvelles_annulees = _retirer_identiques(anciennes_annulees, nouvelles_annulees)
    notifications = []

    def notifier(evenement, message, reference, precedente=None):
        destinataires = set(obtenir_destinataires_seance(db, reference))
        if precedente is not None:
            destinataires.update(obtenir_destinataires_seance(db, precedente))
        notifications.extend(generer_notifications(
            db, evenement, sorted(destinataires), message, seance_id=reference.id,
        ))

    # Une annulation explicite dont toutes les références restent identiques
    # doit être reconnue avant de rapprocher les séances déplacées.
    annulations, anciennes_actives, nouvelles_annulees = _apparier_seances(
        anciennes_actives, nouvelles_annulees, _signature_seance,
    )
    for ancienne_seance, annulee in annulations:
        notifier(
            TypeEvenement.annulation,
            f"Séance annulée : {_libelle_seance(db, ancienne_seance)} "
            f"le {_horaire_seance(db, ancienne_seance)}.",
            annulee, ancienne_seance,
        )

    # Une même cible et un même créneau permettent notamment de reconnaître
    # un changement de salle au milieu de plusieurs séances hebdomadaires.
    paires, anciennes_actives, nouvelles_actives = _apparier_seances(
        anciennes_actives, nouvelles_actives,
        lambda s: (_cle_pedagogique(s), s.date_seance, s.creneau_id),
    )
    autres, anciennes_actives, nouvelles_actives = _apparier_seances(
        anciennes_actives, nouvelles_actives, _cle_pedagogique,
    )
    paires.extend(autres)

    for ancienne_seance, nouvelle_seance in paires:
        libelle = _libelle_seance(db, nouvelle_seance)
        if ancienne_seance.salle_id != nouvelle_seance.salle_id:
            notifier(
                TypeEvenement.changement_salle,
                f"Changement de salle : {libelle} le "
                f"{_horaire_seance(db, nouvelle_seance)}, "
                f"{_libelle_salle(db, ancienne_seance)} → "
                f"{_libelle_salle(db, nouvelle_seance)}.",
                nouvelle_seance, ancienne_seance,
            )
        if (
            ancienne_seance.date_seance != nouvelle_seance.date_seance
            or ancienne_seance.creneau_id != nouvelle_seance.creneau_id
        ):
            notifier(
                TypeEvenement.changement_horaire,
                f"Changement d'horaire : {libelle}, "
                f"du {_horaire_seance(db, ancienne_seance)} "
                f"au {_horaire_seance(db, nouvelle_seance)}.",
                nouvelle_seance, ancienne_seance,
            )

    # Une ancienne séance qui n'a plus aucun équivalent actif peut être
    # signalée comme retirée. En présence de candidats ambigus, ne pas deviner.
    cles_nouvelles = {_cle_pedagogique(s) for s in nouvelles_actives}
    for ancienne_seance in anciennes_actives:
        if _cle_pedagogique(ancienne_seance) not in cles_nouvelles:
            notifier(
                TypeEvenement.annulation,
                f"Séance annulée dans le nouvel emploi du temps : "
                f"{_libelle_seance(db, ancienne_seance)} "
                f"le {_horaire_seance(db, ancienne_seance)}.",
                ancienne_seance,
            )

    # Les rattrapages nouvellement publiés, non déjà présents ou rapprochés.
    # Si des occurrences identiques ont été déplacées de manière ambiguë,
    # laisser le message général expliquer qu'une nouvelle version existe.
    cles_anciennes = {_cle_pedagogique(s) for s in anciennes_actives}
    for seance in nouvelles_actives:
        if (
            seance.type_seance == TypeSeance.rattrapage
            and _cle_pedagogique(seance) not in cles_anciennes
        ):
            notifier(
                TypeEvenement.rattrapage,
                f"Séance de rattrapage : {_libelle_seance(db, seance)} "
                f"le {_horaire_seance(db, seance)}, "
                f"salle {_libelle_salle(db, seance)}.",
                seance,
            )

    return notifications
