"""
Tests du module de détection de conflits.
Règles testées :
1. Enseignant occupé sur deux séances au même créneau
2. Salle occupée sur deux séances au même créneau
3. Groupe déjà en cours
4. Salle trop petite pour l'effectif
"""
from app.services.conflits import detecter_conflits


def test_no_conflict_when_all_free():
    seances = [
        {"enseignant_id": 1, "salle_id": 1, "groupe_id": 1, "creneau_id": 1},
        {"enseignant_id": 2, "salle_id": 2, "groupe_id": 2, "creneau_id": 2},
    ]
    conflicts = detecter_conflits(seances, nouvelle_seance=seances[0])
    assert conflicts == []


def test_enseignant_occupe():
    seances = [
        {"enseignant_id": 1, "salle_id": 1, "groupe_id": 1, "creneau_id": 1},
    ]
    nouvelle = {"enseignant_id": 1, "salle_id": 2, "groupe_id": 2, "creneau_id": 1}
    conflicts = detecter_conflits(seances, nouvelle_seance=nouvelle)
    assert any("enseignant" in c.lower() for c in conflicts)


def test_salle_occupee():
    seances = [
        {"enseignant_id": 1, "salle_id": 1, "groupe_id": 1, "creneau_id": 1},
    ]
    nouvelle = {"enseignant_id": 2, "salle_id": 1, "groupe_id": 2, "creneau_id": 1}
    conflicts = detecter_conflits(seances, nouvelle_seance=nouvelle)
    assert any("salle" in c.lower() for c in conflicts)


def test_groupe_deja_en_cours():
    seances = [
        {"enseignant_id": 1, "salle_id": 1, "groupe_id": 1, "creneau_id": 1},
    ]
    nouvelle = {"enseignant_id": 2, "salle_id": 2, "groupe_id": 1, "creneau_id": 1}
    conflicts = detecter_conflits(seances, nouvelle_seance=nouvelle)
    assert any("groupe" in c.lower() for c in conflicts)


def test_salle_trop_petite():
    salles = {1: {"capacite": 20}}
    groupes = {1: {"effectif": 30}}
    nouvelle = {"enseignant_id": 1, "salle_id": 1, "groupe_id": 1, "creneau_id": 1}
    conflicts = detecter_conflits(
        [], nouvelle_seance=nouvelle, salles=salles, groupes=groupes
    )
    assert any("capacit" in c.lower() for c in conflicts)


def test_multiple_conflicts():
    seances = [
        {"enseignant_id": 1, "salle_id": 1, "groupe_id": 1, "creneau_id": 1},
    ]
    nouvelle = {"enseignant_id": 1, "salle_id": 1, "groupe_id": 1, "creneau_id": 1}
    conflicts = detecter_conflits(seances, nouvelle_seance=nouvelle)
    assert len(conflicts) >= 2


def test_no_conflict_different_creneau():
    seances = [
        {"enseignant_id": 1, "salle_id": 1, "groupe_id": 1, "creneau_id": 1},
    ]
    nouvelle = {"enseignant_id": 1, "salle_id": 1, "groupe_id": 1, "creneau_id": 2}
    conflicts = detecter_conflits(seances, nouvelle_seance=nouvelle)
    assert conflicts == []