"""Seed minimal de démonstration : référentiels + version brouillon + rattachement étudiant."""
from datetime import time
from sqlalchemy import select

from app.database import SessionLocal
from app.models.enums import Cycle, StatutVersion, TypeSalle
from app.models.planning import VersionEmploiDuTemps
from app.models.referentiels import (
    Creneau, Groupe, Module, Promotion, Salle, Section,
)
from app.models.utilisateur import Etudiant


def seed_referentiels():
    db = SessionLocal()
    try:
        # 1) Promotion
        promo = db.scalar(select(Promotion).where(Promotion.code == "L3-INFO"))
        if not promo:
            promo = Promotion(
                code="L3-INFO",
                cycle=Cycle.lmd,
                filiere="Informatique",
                niveau="L3",
                annee_universitaire="2026-2027",
            )
            db.add(promo); db.flush()
            print("Promotion créée :", promo.code, "id=", promo.id)

        # 2) Section
        section = db.scalar(select(Section).where(
            Section.promotion_id == promo.id, Section.code == "S1"))
        if not section:
            section = Section(promotion_id=promo.id, code="S1", effectif=60)
            db.add(section); db.flush()
            print("Section créée :", section.code, "id=", section.id)

        # 3) Groupes
        groupes = {}
        for code, eff in [("G1", 30), ("G2", 30)]:
            g = db.scalar(select(Groupe).where(
                Groupe.section_id == section.id, Groupe.code == code))
            if not g:
                g = Groupe(section_id=section.id, code=code, effectif=eff)
                db.add(g); db.flush()
                print("Groupe créé :", g.code, "id=", g.id)
            groupes[code] = g

        # 4) Salles
        salles_specs = [
            ("101", "A", 30, TypeSalle.td),
            ("102", "A", 25, TypeSalle.td),
            ("B", "Amphi", 120, TypeSalle.amphi),
            ("L1", "Labo", 20, TypeSalle.laboratoire),
        ]
        for numero, bloc, cap, type_s in salles_specs:
            s = db.scalar(select(Salle).where(
                Salle.numero == numero, Salle.bloc == bloc))
            if not s:
                s = Salle(numero=numero, bloc=bloc, type_salle=type_s, capacite=cap)
                db.add(s); db.flush()
                print("Salle créée :", s.bloc, s.numero, "id=", s.id)

        # 5) Modules
        modules_specs = [
            ("ALGO", "Algorithmique", "S1", 45.0, TypeSalle.amphi),
            ("BDD", "Bases de données", "S1", 45.0, TypeSalle.laboratoire),
        ]
        for code, intitule, sem, vol, type_s in modules_specs:
            m = db.scalar(select(Module).where(Module.code == code))
            if not m:
                m = Module(
                    code=code, intitule=intitule, semestre=sem,
                    volume_horaire_prevu=vol, type_salle_requis=type_s,
                )
                db.add(m); db.flush()
                print("Module créé :", m.code, "id=", m.id)

        # 6) Créneaux
        creneaux_specs = [
            ("lundi", time(8, 0), time(10, 0)),
            ("lundi", time(10, 0), time(12, 0)),
            ("mardi", time(8, 0), time(10, 0)),
            ("mardi", time(10, 0), time(12, 0)),
            ("mercredi", time(8, 0), time(10, 0)),
        ]
        for jour, hd, hf in creneaux_specs:
            c = db.scalar(select(Creneau).where(
                Creneau.jour_semaine == jour,
                Creneau.heure_debut == hd,
                Creneau.heure_fin == hf,
            ))
            if not c:
                c = Creneau(jour_semaine=jour, heure_debut=hd, heure_fin=hf)
                db.add(c); db.flush()
                print("Créneau créé :", jour, hd, hf, "id=", c.id)

        # 7) Rattacher l'étudiant de démo au groupe G1
        etu = db.scalar(select(Etudiant).where(Etudiant.email == "etudiant@univ-bejaia.dz"))
        if etu and etu.groupe_id is None:
            etu.groupe_id = groupes["G1"].id
            db.flush()
            print("Étudiant rattaché à G1")

        # 8) Version brouillon pour la promotion
        v = db.scalar(select(VersionEmploiDuTemps).where(
            VersionEmploiDuTemps.promotion_id == promo.id,
            VersionEmploiDuTemps.numero_version == 1,
        ))
        if not v:
            v = VersionEmploiDuTemps(
                promotion_id=promo.id,
                createur_id=None,
                numero_version=1,
                libelle="Brouillon initial",
                statut=StatutVersion.brouillon,
            )
            db.add(v); db.flush()
            print("Version brouillon créée : id=", v.id)

        db.commit()
        print("Seed référentiels terminé.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_referentiels()