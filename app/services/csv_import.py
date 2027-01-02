
"""Import CSV transactionnel des référentiels de SheCodes."""

import csv
import io
import json
import math
import re
import secrets
from datetime import time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Creneau,
    Cycle,
    Enseignant,
    Etudiant,
    Groupe,
    Module,
    Promotion,
    RoleUtilisateur,
    Salle,
    Section,
    TypeSalle,
    Utilisateur,
)

TAILLE_MAX = 5 * 1024 * 1024
LIGNES_MAX = 5000
JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")

# Format : modèle, colonnes obligatoires, colonnes facultatives, clés uniques.
REFERENTIELS = {
    "promotions": (
        Promotion, ("code", "cycle", "filiere", "niveau", "annee_universitaire"),
        (), (("code",),),
    ),
    "sections": (
        Section, ("promotion_id", "code", "effectif"), (),
        (("promotion_id", "code"),),
    ),
    "groupes": (
        Groupe, ("section_id", "code", "effectif"), (),
        (("section_id", "code"),),
    ),
    "salles": (
        Salle, ("numero", "bloc", "type_salle", "capacite"), ("equipements",),
        (("numero", "bloc"),),
    ),
    "creneaux": (
        Creneau, ("jour_semaine", "heure_debut", "heure_fin"), (),
        (("jour_semaine", "heure_debut", "heure_fin"),),
    ),
    "modules": (
        Module,
        ("code", "intitule", "semestre", "volume_horaire_prevu", "type_salle_requis"),
        ("equipements_requis",), (("code",),),
    ),
    "enseignants": (
        Enseignant, ("matricule", "nom", "prenom", "email"),
        ("grade", "specialite", "charge_horaire_max", "voeux"),
        (("matricule",), ("email",)),
    ),
    "etudiants": (
        Etudiant, ("matricule", "nom", "prenom", "email"),
        ("groupe_id",),
        (("matricule",), ("email",)),
    ),
}

TAILLES_TEXTE = {
    "code": 50,
    "numero": 50,
    "bloc": 50,
    "filiere": 120,
    "niveau": 50,
    "annee_universitaire": 20,
    "intitule": 200,
    "semestre": 20,
    "matricule": 50,
    "nom": 100,
    "prenom": 100,
    "email": 255,
    "grade": 100,
    "specialite": 150,
}


def colonnes_csv(ressource: str) -> dict:
    """Fournit les en-têtes attendus pour un modèle CSV."""
    if ressource not in REFERENTIELS:
        raise ValueError("Référentiel non pris en charge.")

    _, obligatoires, facultatives, _ = REFERENTIELS[ressource]
    return {
        "obligatoires": list(obligatoires),
        "facultatives": list(facultatives),
    }


def _convertir_valeur(champ, valeur):
    if champ in (
        "promotion_id",
        "section_id",
        "groupe_id",
        "capacite",
        "effectif",
    ):
        try:
            entier = int(valeur)
        except ValueError:
            raise ValueError(f"{champ} doit être un entier positif.") from None

        if not 0 < entier <= 2147483647:
            raise ValueError(f"{champ} doit être un entier positif valide.")

        return entier

    if champ in ("volume_horaire_prevu", "charge_horaire_max"):
        try:
            nombre = float(valeur.replace(",", "."))
        except ValueError:
            raise ValueError(f"{champ} doit être un nombre positif ou nul.") from None

        if not math.isfinite(nombre) or nombre < 0:
            raise ValueError(f"{champ} doit être un nombre positif ou nul.")

        return nombre

    if champ == "cycle":
        try:
            return Cycle(valeur.lower())
        except ValueError:
            raise ValueError("Cycle invalide (ingenieur ou lmd).") from None

    if champ in ("type_salle", "type_salle_requis"):
        try:
            return TypeSalle(valeur.lower())
        except ValueError:
            raise ValueError(
                f"{champ} invalide (amphi, td, tp ou laboratoire)."
            ) from None

    if champ == "jour_semaine":
        jour = valeur.lower()
        if jour not in JOURS:
            raise ValueError("jour_semaine doit être un jour en français.")
        return jour

    if champ in ("heure_debut", "heure_fin"):
        try:
            horaire = time.fromisoformat(valeur)
        except ValueError:
            raise ValueError(f"{champ} doit respecter le format HH:MM.") from None

        if horaire.tzinfo is not None:
            raise ValueError(f"{champ} doit être une heure locale sans fuseau.")

        return horaire

    if champ in ("equipements", "equipements_requis", "voeux"):
        try:
            donnees = json.loads(valeur)
        except (ValueError, RecursionError):
            raise ValueError(f"{champ} doit contenir du JSON valide.") from None

        if not isinstance(donnees, (dict, list)):
            raise ValueError(f"{champ} doit contenir une liste ou un objet JSON.")

        try:
            json.dumps(donnees, allow_nan=False)
        except ValueError:
            raise ValueError(f"{champ} contient une valeur JSON invalide.") from None

        return donnees

    if len(valeur) > TAILLES_TEXTE[champ]:
        raise ValueError(f"{champ} dépasse {TAILLES_TEXTE[champ]} caractères.")

    if champ == "email":
        valeur = valeur.lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", valeur):
            raise ValueError("Adresse email invalide.")

    return valeur


def _convertir_ligne(ligne, obligatoires, facultatives):
    donnees = {}

    for champ in obligatoires + facultatives:
        valeur = (ligne.get(champ) or "").strip()

        if not valeur:
            if champ in obligatoires:
                raise ValueError(f"Le champ {champ} est obligatoire.")
            continue

        if "\x00" in valeur:
            raise ValueError(f"Le champ {champ} contient un caractère interdit.")

        donnees[champ] = _convertir_valeur(champ, valeur)

    if "heure_debut" in donnees and donnees["heure_fin"] <= donnees["heure_debut"]:
        raise ValueError("heure_fin doit être postérieure à heure_debut.")

    return donnees


def _verifier_references(db, donnees):
    if "promotion_id" in donnees:
        if db.get(Promotion, donnees["promotion_id"]) is None:
            raise ValueError("promotion_id inexistant en base.")

    if "section_id" in donnees:
        if db.get(Section, donnees["section_id"]) is None:
            raise ValueError("section_id inexistant en base.")

    if "groupe_id" in donnees:
        if db.get(Groupe, donnees["groupe_id"]) is None:
            raise ValueError("groupe_id inexistant en base.")


def _verifier_doublons(db, modele, donnees, cles_uniques, cles_vues):
    # Les matricules et emails sont uniques globalement dans utilisateurs.
    modele_unique = Utilisateur if modele in (Enseignant, Etudiant) else modele

    nouvelles_cles = []

    for champs in cles_uniques:
        valeurs = tuple(donnees[champ] for champ in champs)
        cle = (champs, valeurs)

        if cle in cles_vues:
            raise ValueError(f"Doublon dans le CSV : {', '.join(champs)}.")

        conditions = []

        for champ, valeur in zip(champs, valeurs):
            colonne = getattr(modele_unique, champ)

            if champ == "email":
                colonne = func.lower(colonne)
            elif champ == "jour_semaine":
                colonne = func.lower(func.trim(colonne))

            conditions.append(colonne == valeur)

        existe = db.scalar(
            select(modele_unique.id).where(*conditions).limit(1)
        )

        if existe is not None:
            raise ValueError(
                f"Doublon déjà présent en base : {', '.join(champs)}."
            )

        nouvelles_cles.append(cle)

    cles_vues.update(nouvelles_cles)


def _hacher_mot_de_passe_import():
    """Génère un mot de passe aléatoire et conserve uniquement son hash."""
    from app.security import hash_password

    return hash_password(secrets.token_urlsafe(32))


def importer_csv(
    db: Session,
    ressource: str,
    contenu: bytes | str,
    *,
    hacher_mot_de_passe=None,
) -> dict:
    """Valide un CSV complet puis ajoute les lignes dans la transaction courante.

    Aucun enregistrement n'est ajouté si une ligne est invalide.
    Le commit/rollback est effectué par l'appelant.
    """
    if ressource not in REFERENTIELS:
        raise ValueError("Référentiel non pris en charge.")

    modele, obligatoires, facultatives, cles_uniques = REFERENTIELS[ressource]

    def resultat_erreur(ligne, message):
        return {
            "importes": 0,
            "erreurs": [{"ligne": ligne, "message": message}],
        }

    if not isinstance(contenu, (str, bytes)):
        raise ValueError("Le contenu CSV doit être du texte ou des octets.")

    try:
        taille = (
            len(contenu.encode("utf-8"))
            if isinstance(contenu, str)
            else len(contenu)
        )

        if taille > TAILLE_MAX:
            return resultat_erreur(1, "Le fichier CSV dépasse 5 Mio.")

        texte = (
            contenu.decode("utf-8-sig")
            if isinstance(contenu, bytes)
            else contenu.lstrip("\ufeff")
        )

    except UnicodeError:
        return resultat_erreur(1, "Le fichier doit être encodé en UTF-8.")

    if not texte.strip():
        return resultat_erreur(1, "Fichier CSV vide.")

    try:
        dialecte = csv.Sniffer().sniff(
            texte.splitlines()[0],
            delimiters=",;",
        )

        lecteur = csv.DictReader(
            io.StringIO(texte, newline=""),
            delimiter=dialecte.delimiter,
            strict=True,
        )

        entetes = [
            champ.strip()
            for champ in (lecteur.fieldnames or [])
        ]

        if len(set(entetes)) != len(entetes):
            return resultat_erreur(1, "En-têtes CSV en double.")

        lecteur.fieldnames = entetes

        manquants = sorted(set(obligatoires) - set(entetes))
        inconnus = sorted(set(entetes) - set(obligatoires + facultatives))

        if manquants or inconnus:
            erreurs_entete = []

            if manquants:
                erreurs_entete.append(
                    "Colonnes manquantes : " + ", ".join(manquants)
                )

            if inconnus:
                erreurs_entete.append(
                    "Colonnes non autorisées : " + ", ".join(inconnus)
                )

            return resultat_erreur(1, "; ".join(erreurs_entete))

        erreurs = []
        lignes_valides = []
        cles_vues = set()

        for indice, ligne in enumerate(lecteur, start=1):
            numero_ligne = lecteur.line_num

            if indice > LIGNES_MAX:
                return resultat_erreur(
                    numero_ligne,
                    "Maximum 5000 lignes par fichier.",
                )

            if None in ligne or any(
                valeur is None for valeur in ligne.values()
            ):
                erreurs.append({
                    "ligne": numero_ligne,
                    "message": "Nombre de colonnes incorrect.",
                })
                continue

            if not any(valeur.strip() for valeur in ligne.values()):
                continue

            try:
                donnees = _convertir_ligne(
                    ligne,
                    obligatoires,
                    facultatives,
                )

                _verifier_references(db, donnees)

                _verifier_doublons(
                    db,
                    modele,
                    donnees,
                    cles_uniques,
                    cles_vues,
                )

            except ValueError as erreur:
                erreurs.append({
                    "ligne": numero_ligne,
                    "message": str(erreur),
                })
                continue

            lignes_valides.append(donnees)

    except csv.Error:
        return resultat_erreur(
            lecteur.line_num if "lecteur" in locals() else 1,
            "Format CSV incorrect (virgule ou point-virgule attendu).",
        )

    if erreurs:
        return {"importes": 0, "erreurs": erreurs}

    if not lignes_valides:
        return resultat_erreur(
            1,
            "Le fichier ne contient aucune donnée.",
        )

    objets = []

    for donnees in lignes_valides:
        if modele in (Enseignant, Etudiant):
            mot_de_passe_hash = (
                hacher_mot_de_passe(secrets.token_urlsafe(32))
                if hacher_mot_de_passe is not None
                else _hacher_mot_de_passe_import()
            )

            role = (
                RoleUtilisateur.enseignant
                if modele is Enseignant
                else RoleUtilisateur.etudiant
            )

            donnees = dict(
                donnees,
                role=role,
                actif=False,
                mot_de_passe_hash=mot_de_passe_hash,
            )

        objets.append(modele(**donnees))

    db.add_all(objets)
    db.flush()

    return {
        "importes": len(objets),
        "erreurs": [],
    }
