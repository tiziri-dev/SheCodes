"""Création et consultation des notifications métier de SheCodes."""

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Enseignant,
    Etudiant,
    Groupe,
    Notification,
    Seance,
    Section,
    StatutSeance,
    TypeEvenement,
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
