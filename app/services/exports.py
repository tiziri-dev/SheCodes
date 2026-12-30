"""Exports PDF, Excel et iCalendar des emplois du temps publiés."""

from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    Creneau,
    Enseignant,
    Groupe,
    Module,
    Promotion,
    Salle,
    Seance,
    Section,
    StatutSeance,
    StatutVersion,
    VersionEmploiDuTemps,
)

COLONNES = (
    "Date", "Début", "Fin", "Promotion", "Groupe / Section",
    "Module", "Type", "Enseignant", "Salle",
)


def recuperer_seances_export(
    db: Session, *, groupe_id: int | None = None,
    enseignant_id: int | None = None, version_id: int | None = None,
    date_debut: date | None = None, date_fin: date | None = None,
) -> list[dict]:
    """Récupère les séances non annulées des versions publiées.

    Le choix des filtres autorisés (groupe de l'étudiant, enseignant connecté,
    promotion) relève de la route et de ses contrôles d'accès.
    """
    if groupe_id is None and enseignant_id is None and version_id is None:
        raise ValueError("Un groupe, un enseignant ou une version est obligatoire.")

    if isinstance(date_debut, str):
        date_debut = date.fromisoformat(date_debut)
    if isinstance(date_fin, str):
        date_fin = date.fromisoformat(date_fin)
    if date_debut is not None and date_fin is not None and date_debut > date_fin:
        raise ValueError("La date de fin doit être postérieure ou égale au début.")

    requete = (
        select(Seance, Promotion, Module, Enseignant, Salle, Creneau, Groupe, Section)
        .select_from(Seance)
        .join(VersionEmploiDuTemps, Seance.version_id == VersionEmploiDuTemps.id)
        .join(Promotion, VersionEmploiDuTemps.promotion_id == Promotion.id)
        .join(Module, Seance.module_id == Module.id)
        .outerjoin(Enseignant, Seance.enseignant_id == Enseignant.id)
        .outerjoin(Salle, Seance.salle_id == Salle.id)
        .outerjoin(Creneau, Seance.creneau_id == Creneau.id)
        .outerjoin(Groupe, Seance.groupe_id == Groupe.id)
        .outerjoin(Section, Section.id == func.coalesce(Groupe.section_id, Seance.section_id))
        .where(
            VersionEmploiDuTemps.statut == StatutVersion.publiee,
            Seance.statut != StatutSeance.annulee,
        )
    )

    if groupe_id is not None:
        groupe = db.get(Groupe, groupe_id)
        if groupe is None:
            raise ValueError("Groupe inexistant.")
        # Le groupe reçoit ses propres séances et les cours de sa section.
        requete = requete.where(or_(
            Seance.groupe_id == groupe.id,
            Seance.groupe_id.is_(None) & (Seance.section_id == groupe.section_id),
        ))

    if enseignant_id is not None:
        if db.get(Enseignant, enseignant_id) is None:
            raise ValueError("Enseignant inexistant.")
        requete = requete.where(Seance.enseignant_id == enseignant_id)

    if version_id is not None:
        version = db.get(VersionEmploiDuTemps, version_id)
        if version is None:
            raise ValueError("Version inexistante.")
        if version.statut != StatutVersion.publiee:
            raise ValueError("Seules les versions publiées peuvent être exportées.")
        requete = requete.where(Seance.version_id == version_id)

    if date_debut is not None:
        requete = requete.where(Seance.date_seance >= date_debut)
    if date_fin is not None:
        requete = requete.where(Seance.date_seance <= date_fin)

    lignes = []
    for seance, promotion, module, enseignant, salle, creneau, groupe, section in db.execute(
        requete.order_by(Seance.date_seance, Creneau.heure_debut, Seance.id)
    ):
        if groupe is not None:
            cible = f"{section.code} / {groupe.code}" if section else groupe.code
        elif section is not None:
            cible = f"Section {section.code}"
        else:
            cible = "Non affecté"

        lignes.append({
            "id": seance.id,
            "date_seance": seance.date_seance,
            "heure_debut": creneau.heure_debut if creneau else None,
            "heure_fin": creneau.heure_fin if creneau else None,
            "promotion": promotion.code,
            "cible": cible,
            "module": f"{module.code} - {module.intitule}",
            "type_seance": seance.type_seance.value,
            "enseignant": (
                f"{enseignant.nom} {enseignant.prenom}" if enseignant else "Non affecté"
            ),
            "salle": (
                f"{salle.bloc} / {salle.numero}" if salle else "Non affectée"
            ),
        })

    return lignes


def _valeurs_ligne(seance):
    return (
        seance["date_seance"], seance["heure_debut"], seance["heure_fin"],
        seance["promotion"], seance["cible"], seance["module"],
        seance["type_seance"], seance["enseignant"], seance["salle"],
    )


def generer_pdf(seances: list[dict]) -> bytes:
    """Produit un document PDF paginé; nécessite ReportLab."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

    tampon = BytesIO()
    document = SimpleDocTemplate(
        tampon, pagesize=landscape(A4), leftMargin=28, rightMargin=28,
        topMargin=30, bottomMargin=36, title="SheCodes - Emploi du temps",
    )
    styles = getSampleStyleSheet()
    style_cellule = ParagraphStyle(
        "Cellule", parent=styles["Normal"], fontSize=8, leading=10,
    )
    style_entete = ParagraphStyle(
        "Entete", parent=style_cellule, fontName="Helvetica-Bold",
        textColor=colors.white,
    )

    def cellule(valeur):
        texte = "" if valeur is None else str(valeur)
        return Paragraph(escape(texte), style_cellule)

    contenu = [
        Paragraph("SheCodes - Emploi du temps publié", styles["Title"]),
        Spacer(1, 12),
    ]
    lignes = [[Paragraph(escape(nom), style_entete) for nom in COLONNES]]
    for seance in seances:
        valeurs = list(_valeurs_ligne(seance))
        valeurs[0] = valeurs[0].strftime("%d/%m/%Y")
        valeurs[1] = valeurs[1].strftime("%H:%M") if valeurs[1] else "-"
        valeurs[2] = valeurs[2].strftime("%H:%M") if valeurs[2] else "-"
        lignes.append([cellule(valeur) for valeur in valeurs])

    if not seances:
        contenu.append(Paragraph("Aucune séance pour les filtres sélectionnés.", styles["Normal"]))
    else:
        tableau = LongTable(
            lignes, colWidths=[58, 43, 43, 65, 87, 170, 45, 136, 93],
            repeatRows=1, hAlign="CENTER",
        )
        tableau.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#17365D")),
        ]))
        contenu.append(tableau)

    def pied_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(doc.pagesize[0] - 28, 19, f"Page {doc.page}")
        canvas.restoreState()

    document.build(contenu, onFirstPage=pied_page, onLaterPages=pied_page)
    return tampon.getvalue()


def generer_excel(seances: list[dict]) -> bytes:
    """Produit un véritable classeur XLSX; nécessite openpyxl."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    classeur = Workbook()
    feuille = classeur.active
    feuille.title = "Emploi du temps"
    feuille.append(COLONNES)

    for seance in seances:
        feuille.append(_valeurs_ligne(seance))
        for cellule in feuille[feuille.max_row]:
            # Empêche l'exécution de formules provenant de données importées.
            if isinstance(cellule.value, str):
                cellule.data_type = "s"
            cellule.alignment = Alignment(vertical="top", wrap_text=True)
        feuille.cell(feuille.max_row, 1).number_format = "DD/MM/YYYY"
        feuille.cell(feuille.max_row, 2).number_format = "HH:MM"
        feuille.cell(feuille.max_row, 3).number_format = "HH:MM"

    for cellule in feuille[1]:
        cellule.font = Font(color="FFFFFF", bold=True)
        cellule.fill = PatternFill("solid", fgColor="17365D")
    for indice, largeur in enumerate((14, 10, 10, 16, 23, 42, 14, 30, 20), start=1):
        feuille.column_dimensions[get_column_letter(indice)].width = largeur

    feuille.freeze_panes = "A2"
    feuille.auto_filter.ref = feuille.dimensions
    tampon = BytesIO()
    classeur.save(tampon)
    return tampon.getvalue()


def _echapper_ics(valeur):
    return (
        str(valeur)
        .replace("\\", "\\\\")
        .replace("\r\n", "\n").replace("\r", "\n")
        .replace("\n", "\\n")
        .replace(";", "\\;").replace(",", "\\,")
    )


def _plier_ligne_ics(ligne):
    """Replie les lignes iCalendar à 75 octets, sans couper l'UTF-8."""
    morceaux = []
    courant = ""
    for caractere in ligne:
        if len((courant + caractere).encode("utf-8")) > 75:
            morceaux.append(courant)
            courant = " " + caractere
        else:
            courant += caractere
    morceaux.append(courant)
    return "\r\n".join(morceaux)


def generer_ics(seances: list[dict]) -> bytes:
    """Produit un calendrier iCalendar importable dans un agenda."""
    try:
        fuseau = ZoneInfo("Africa/Algiers")
    except ZoneInfoNotFoundError:
        # Horaire du département (Algérie, UTC+1), si tzdata manque dans Docker.
        fuseau = timezone(timedelta(hours=1))

    lignes = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//SheCodes//EDT//FR",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
    ]
    horodatage = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for seance in seances:
        if seance["heure_debut"] is None or seance["heure_fin"] is None:
            raise ValueError("Impossible d'exporter en ICS une séance sans horaire.")

        debut = datetime.combine(
            seance["date_seance"], seance["heure_debut"], tzinfo=fuseau
        ).astimezone(timezone.utc)
        fin = datetime.combine(
            seance["date_seance"], seance["heure_fin"], tzinfo=fuseau
        ).astimezone(timezone.utc)

        lignes.extend([
            "BEGIN:VEVENT",
            f"UID:shecodes-seance-{seance['id']}@shecodes.local",
            f"DTSTAMP:{horodatage}",
            f"DTSTART:{debut.strftime('%Y%m%dT%H%M%SZ')}",
            f"DTEND:{fin.strftime('%Y%m%dT%H%M%SZ')}",
            "SUMMARY:" + _echapper_ics(f"{seance['module']} ({seance['type_seance']})"),
            "LOCATION:" + _echapper_ics(seance["salle"]),
            "DESCRIPTION:" + _echapper_ics(
                f"{seance['enseignant']}\n{seance['promotion']} - {seance['cible']}"
            ),
            "END:VEVENT",
        ])

    lignes.append("END:VCALENDAR")
    return ("\r\n".join(_plier_ligne_ics(ligne) for ligne in lignes) + "\r\n").encode("utf-8")


def exporter_emploi_du_temps(db: Session, format_export: str, **filtres) -> tuple[bytes, str, str]:
    """Retourne (contenu, type MIME, nom de fichier) pour une future route API."""
    format_export = format_export.strip().lower()
    formats = {
        "pdf": (generer_pdf, "application/pdf", "emploi_du_temps.pdf"),
        "excel": (
            generer_excel,
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "emploi_du_temps.xlsx",
        ),
        "ics": (generer_ics, "text/calendar; charset=utf-8", "emploi_du_temps.ics"),
    }
    if format_export == "xlsx":
        format_export = "excel"
    if format_export not in formats:
        raise ValueError("Format d'export invalide (pdf, excel ou ics).")

    generer, type_mime, nom_fichier = formats[format_export]
    seances = recuperer_seances_export(db, **filtres)
    return generer(seances), type_mime, nom_fichier
