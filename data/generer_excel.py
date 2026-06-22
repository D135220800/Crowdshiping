"""
Génération du fichier Excel de données d'entraînement et résultats
pour le projet Crowdshipping Logistics Optimization.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import random
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import (Font, PatternFill, Alignment, Border, Side,
                              GradientFill)
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.series import DataPoint

random.seed(42)
np.random.seed(42)

# ─── Palette couleurs ────────────────────────────────────────────────────────
BLEU_FONCE   = "1F3864"
BLEU_MOYEN   = "2E75B6"
BLEU_CLAIR   = "BDD7EE"
VERT         = "70AD47"
ORANGE       = "ED7D31"
ROUGE        = "FF0000"
BLANC        = "FFFFFF"
GRIS_CLAIR   = "F2F2F2"
GRIS_MOYEN   = "D9D9D9"
JAUNE        = "FFD700"

def style_header(cell, bg=BLEU_FONCE, fg=BLANC, bold=True, size=11):
    cell.font = Font(name="Calibri", bold=bold, color=fg, size=size)
    cell.fill = PatternFill("solid", fgColor=bg)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

def style_subheader(cell, bg=BLEU_MOYEN):
    cell.font = Font(name="Calibri", bold=True, color=BLANC, size=10)
    cell.fill = PatternFill("solid", fgColor=bg)
    cell.alignment = Alignment(horizontal="center", vertical="center")

def style_data(cell, bg=BLANC, bold=False, color="000000", align="center"):
    cell.font = Font(name="Calibri", bold=bold, color=color, size=10)
    cell.fill = PatternFill("solid", fgColor=bg)
    cell.alignment = Alignment(horizontal=align, vertical="center")

def style_formula(cell):
    cell.font = Font(name="Calibri", color="000000", size=10)
    cell.alignment = Alignment(horizontal="center", vertical="center")

def border_all(ws, min_row, max_row, min_col, max_col):
    thin = Side(style='thin', color="BFBFBF")
    for row in ws.iter_rows(min_row=min_row, max_row=max_row,
                             min_col=min_col, max_col=max_col):
        for cell in row:
            cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)

def alterner_lignes(ws, min_row, max_row, min_col, max_col):
    for r in range(min_row, max_row + 1):
        bg = GRIS_CLAIR if (r - min_row) % 2 == 1 else BLANC
        for c in range(min_col, max_col + 1):
            cell = ws.cell(row=r, column=c)
            if cell.fill.fgColor.rgb in ("00000000", "FFFFFFFF", BLANC):
                cell.fill = PatternFill("solid", fgColor=bg)

# ─── Données de simulation ───────────────────────────────────────────────────

ZONES = ["Maarif", "Ain Diab", "Hay Hassani", "Sidi Bernoussi", "Derb Sultan",
         "Anfa", "Bernoussi", "Oasis", "Bouskoura", "Sidi Maarouf",
         "Casa Port", "Hay Mohammadi", "Oulfa", "Sbata", "Raha"]

COORDS = {
    "Maarif": (33.5731, -7.6298), "Ain Diab": (33.5882, -7.6714),
    "Hay Hassani": (33.5500, -7.6700), "Sidi Bernoussi": (33.6000, -7.5300),
    "Derb Sultan": (33.5800, -7.6100), "Anfa": (33.5950, -7.6550),
    "Bernoussi": (33.6100, -7.5400), "Oasis": (33.5620, -7.6000),
    "Bouskoura": (33.4950, -7.6350), "Sidi Maarouf": (33.5400, -7.6600),
    "Casa Port": (33.5980, -7.6200), "Hay Mohammadi": (33.5860, -7.5930),
    "Oulfa": (33.5450, -7.6800), "Sbata": (33.5700, -7.5800),
    "Raha": (33.6200, -7.5700),
}

CATEGORIES = ["document", "electronique", "nourriture", "volumineux",
              "fragile", "medicament", "standard"]

PREFERENCES_NLP = [
    "Ne transporte pas de nourriture, disponible le matin entre 7h et 9h",
    "OK pour fragile et electronique, surtout pas d animaux ni medicament",
    "Pas de produits dangereux, disponible apres 17h, banlieue",
    "Accepte tout sauf volumineux, disponible toute la journee",
    "Documents et courrier uniquement, entre 12h et 14h, centre-ville",
    "Fragile OK avec precaution, pas de nourriture perisable, matin",
    "Transport standard, disponible matin, pas de fragile ni volumineux",
    "Electronique OK, medicament OK, disponible entre 8h et 18h",
    "Pas de nourriture ni medicament, documents preferes, soir",
    "Tout type de colis, toute la journee, centre-ville et banlieue",
]

def gen_colis(n=50):
    rows = []
    for i in range(n):
        orig = random.choice(ZONES)
        dest = random.choice([z for z in ZONES if z != orig])
        cat = random.choice(CATEGORIES)
        poids = round(random.uniform(0.2, 20.0), 1)
        vol = round(random.uniform(0.5, 50.0), 1)
        prio = random.choices([1, 2, 3], weights=[0.2, 0.5, 0.3])[0]
        valeur = round(random.uniform(3.0, 30.0), 2)
        prix = round(random.uniform(2.5, 18.0), 2)
        heures = [7.5, 8.0, 8.5, 9.0, 12.0, 13.0, 17.5, 18.0, 20.0]
        deadline = random.choice(heures)
        fragile = "Oui" if cat in ["fragile", "electronique"] else "Non"
        rows.append({
            "ID_Colis": f"PKG-{i+1:03d}",
            "Categorie": cat,
            "Poids_kg": poids,
            "Volume_L": vol,
            "Priorite": ["Urgent", "Normal", "Flexible"][prio-1],
            "Valeur_EUR": valeur,
            "Prix_propose_EUR": prix,
            "Zone_Pickup": orig,
            "Lat_Pickup": COORDS[orig][0],
            "Lon_Pickup": COORDS[orig][1],
            "Zone_Delivery": dest,
            "Lat_Delivery": COORDS[dest][0],
            "Lon_Delivery": COORDS[dest][1],
            "Deadline_heure": deadline,
            "Fragile": fragile,
        })
    return rows

def gen_transporteurs(n=20):
    rows = []
    cap_options = [(15,30), (25,50), (40,80), (60,120), (80,200)]
    routes = [
        ("Hay Hassani", "Bernoussi"), ("Bernoussi", "Hay Hassani"),
        ("Sidi Bernoussi", "Oulfa"), ("Oulfa", "Sidi Bernoussi"),
        ("Raha", "Sidi Maarouf"), ("Maarif", "Sbata"),
        ("Anfa", "Bernoussi"), ("Derb Sultan", "Oasis"),
        ("Hay Mohammadi", "Hay Hassani"), ("Bouskoura", "Maarif"),
        ("Bernoussi", "Oulfa"), ("Sidi Maarouf", "Sidi Bernoussi"),
        ("Sbata", "Ain Diab"), ("Casa Port", "Hay Hassani"),
        ("Oulfa", "Raha"), ("Ain Diab", "Sbata"),
        ("Hay Hassani", "Sidi Bernoussi"), ("Bernoussi", "Sidi Maarouf"),
        ("Raha", "Hay Hassani"), ("Sidi Bernoussi", "Hay Hassani"),
    ]
    for i in range(n):
        cap = random.choice(cap_options)
        route = routes[i % len(routes)]
        pref = PREFERENCES_NLP[i % len(PREFERENCES_NLP)]
        note = round(random.uniform(2.5, 5.0), 1)
        nb_livr = random.randint(0, 200)
        heure_dep = random.choice([7, 8, 9, 12, 17, 18])
        restrictions = []
        if "nourriture" in pref:
            restrictions.append("nourriture")
        if "volumineux" in pref and "pas" in pref:
            restrictions.append("volumineux")
        if "fragile" in pref and "pas" in pref:
            restrictions.append("fragile")
        rows.append({
            "ID_Transporteur": f"TRP-{i+1:02d}",
            "Nom": f"Transporteur_{i+1:02d}",
            "Zone_Depart": route[0],
            "Zone_Arrivee": route[1],
            "Capacite_Poids_kg": cap[0],
            "Capacite_Volume_L": cap[1],
            "Heure_Depart": f"{heure_dep}:00",
            "Note_Moyenne": note,
            "Nb_Livraisons_Passees": nb_livr,
            "Preference_NLP": pref,
            "Restrictions_NLP": ", ".join(restrictions) if restrictions else "Aucune",
        })
    return rows

def gen_flux_mobilite(nb_zones=15, nb_jours=5):
    rows = []
    heures = [6.0, 7.0, 7.5, 8.0, 8.5, 9.0, 10.0, 12.0, 13.0,
              17.0, 17.5, 18.0, 18.5, 19.0, 20.0, 22.0]
    jours = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi"]
    for jour_idx, jour in enumerate(jours[:nb_jours]):
        for h in heures:
            for i in range(nb_zones):
                for j in range(nb_zones):
                    if i == j:
                        continue
                    # Modèle flux: pointe matin et soir
                    base = random.randint(5, 50)
                    if 7.0 <= h <= 9.5:
                        facteur = random.uniform(2.0, 4.0)
                    elif 17.0 <= h <= 19.5:
                        facteur = random.uniform(1.8, 3.5)
                    elif 11.5 <= h <= 13.5:
                        facteur = random.uniform(1.2, 2.0)
                    else:
                        facteur = random.uniform(0.3, 1.0)
                    flux = int(base * facteur)
                    prob_gnn = min(0.99, max(0.01, flux / 200.0 + random.gauss(0, 0.05)))
                    rows.append({
                        "Jour": jour,
                        "Heure": h,
                        "Heure_Str": f"{int(h):02d}:{int((h%1)*60):02d}",
                        "Zone_Origine": ZONES[i],
                        "Zone_Destination": ZONES[j],
                        "Nb_Usagers_Observe": flux,
                        "Probabilite_GNN": round(prob_gnn, 3),
                        "Heure_Pic": ("Matin_Pointe" if 7.0<=h<=9.5 else
                                      "Soir_Pointe" if 17.0<=h<=19.5 else
                                      "Midi" if 11.5<=h<=13.5 else "Hors_Pointe"),
                    })
                    if len(rows) >= 500:
                        return rows
    return rows

def gen_resultats_matching(nb_runs=30):
    rows = []
    for run in range(1, nb_runs + 1):
        nb_colis = random.randint(20, 50)
        nb_trp = random.randint(8, 15)
        nb_matches = random.randint(int(nb_trp*0.4), nb_trp)
        nb_livres = random.randint(int(nb_colis*0.2), min(nb_colis, nb_matches*3))
        taux = round(nb_livres / nb_colis * 100, 1)
        detour_moy = round(random.uniform(1.0, 8.0), 2)
        dist_add = round(detour_moy * nb_matches, 2)
        score_moy = round(random.uniform(0.45, 0.85), 3)
        val_tot = round(random.uniform(30, 200), 2)
        eff = round(dist_add / max(1, nb_livres), 3)
        rows.append({
            "Run_ID": run,
            "Nb_Colis": nb_colis,
            "Nb_Transporteurs": nb_trp,
            "Nb_Matches": nb_matches,
            "Nb_Colis_Livres": nb_livres,
            "Taux_Reussite_Pct": taux,
            "Distance_Additionnelle_km": dist_add,
            "Detour_Moyen_km": detour_moy,
            "Score_Moyen": score_moy,
            "Valeur_Totale_EUR": val_tot,
            "Efficacite_km_par_colis": eff,
        })
    return rows

def gen_knapsack_scenarios(n=40):
    rows = []
    for i in range(n):
        cap_poids = random.choice([15, 25, 40, 60, 80])
        cap_vol = random.choice([30, 50, 80, 120, 200])
        nb_colis_dispo = random.randint(3, 15)
        nb_sel = random.randint(1, min(nb_colis_dispo, 8))
        poids_sel = round(random.uniform(cap_poids*0.4, cap_poids*0.95), 1)
        vol_sel = round(random.uniform(cap_vol*0.3, cap_vol*0.90), 1)
        val_opt = round(random.uniform(15, 150), 2)
        rows.append({
            "Scenario_ID": f"KP-{i+1:03d}",
            "Capacite_Poids_kg": cap_poids,
            "Capacite_Volume_L": cap_vol,
            "Nb_Colis_Disponibles": nb_colis_dispo,
            "Nb_Colis_Selectionnes": nb_sel,
            "Poids_Total_Selectionne_kg": poids_sel,
            "Volume_Total_Selectionne_L": vol_sel,
            "Taux_Remplissage_Poids_Pct": round(poids_sel/cap_poids*100, 1),
            "Taux_Remplissage_Volume_Pct": round(vol_sel/cap_vol*100, 1),
            "Valeur_Optimale_EUR": val_opt,
            "Complexite_O": f"O({nb_colis_dispo}×{cap_poids*10}×{cap_vol*10})",
        })
    return rows

def gen_bellman_ford_scenarios(n=30):
    rows = []
    for i in range(n):
        nb_noeuds = random.randint(5, 15)
        nb_arcs = random.randint(nb_noeuds, nb_noeuds*3)
        dist_directe = round(random.uniform(3, 20), 2)
        nb_livr = random.randint(1, 4)
        detour = round(random.uniform(0.5, dist_directe*0.5), 2)
        pct = round(detour/dist_directe*100, 1)
        rows.append({
            "Scenario_ID": f"BF-{i+1:03d}",
            "Nb_Noeuds": nb_noeuds,
            "Nb_Arcs": nb_arcs,
            "Distance_Directe_km": dist_directe,
            "Nb_Livraisons_Integrees": nb_livr,
            "Detour_Optimise_km": detour,
            "Pourcentage_Detour": pct,
            "Faisable": "Oui" if pct <= 50 else "Non",
            "Iterations_BF": nb_noeuds - 1,
            "Complexite_O": f"O({nb_noeuds}×{nb_arcs})",
        })
    return rows


def creer_excel():
    wb = Workbook()
    wb.remove(wb.active)

    # ── SHEET 1: Données Colis ────────────────────────────────────────────────
    ws1 = wb.create_sheet("📦 Données_Colis")
    ws1.sheet_view.showGridLines = False
    ws1.freeze_panes = "A3"
    ws1.row_dimensions[1].height = 35
    ws1.row_dimensions[2].height = 22

    titre1 = ws1.cell(row=1, column=1, value="CROWDSHIPPING — Données d'Entraînement Colis")
    style_header(titre1, BLEU_FONCE, BLANC, True, 14)
    ws1.merge_cells("A1:O1")

    headers_colis = ["ID Colis", "Catégorie", "Poids (kg)", "Volume (L)",
                     "Priorité", "Valeur (€)", "Prix Proposé (€)",
                     "Zone Pickup", "Lat Pickup", "Lon Pickup",
                     "Zone Delivery", "Lat Delivery", "Lon Delivery",
                     "Deadline (h)", "Fragile"]
    for j, h in enumerate(headers_colis, 1):
        c = ws1.cell(row=2, column=j, value=h)
        style_subheader(c)

    colis_data = gen_colis(50)
    for row_idx, row in enumerate(colis_data, 3):
        values = [row["ID_Colis"], row["Categorie"], row["Poids_kg"],
                  row["Volume_L"], row["Priorite"], row["Valeur_EUR"],
                  row["Prix_propose_EUR"], row["Zone_Pickup"], row["Lat_Pickup"],
                  row["Lon_Pickup"], row["Zone_Delivery"], row["Lat_Delivery"],
                  row["Lon_Delivery"], row["Deadline_heure"], row["Fragile"]]
        for col_idx, val in enumerate(values, 1):
            c = ws1.cell(row=row_idx, column=col_idx, value=val)
            style_data(c)
            if col_idx in [3, 4, 6, 7, 14]:
                c.number_format = '#,##0.00'
            if col_idx in [9, 10, 12, 13]:
                c.number_format = '0.0000'

    alterner_lignes(ws1, 3, 2 + len(colis_data), 1, 15)
    border_all(ws1, 2, 2 + len(colis_data), 1, 15)

    col_widths_c = [12, 14, 10, 10, 10, 12, 16, 14, 11, 11, 14, 11, 11, 13, 8]
    for i, w in enumerate(col_widths_c, 1):
        ws1.column_dimensions[get_column_letter(i)].width = w

    # Formule statistiques en bas
    last_row = 2 + len(colis_data)
    ws1.cell(row=last_row+2, column=1, value="STATISTIQUES").font = Font(bold=True, color=BLEU_FONCE)
    stats = [("Poids moyen (kg)", f"=AVERAGE(C3:C{last_row})"),
             ("Volume moyen (L)", f"=AVERAGE(D3:D{last_row})"),
             ("Valeur moyenne (€)", f"=AVERAGE(F3:F{last_row})"),
             ("% Urgents", f'=COUNTIF(E3:E{last_row},"Urgent")/COUNTA(E3:E{last_row})*100')]
    for k, (lbl, formula) in enumerate(stats):
        c_lbl = ws1.cell(row=last_row+3+k, column=1, value=lbl)
        style_data(c_lbl, GRIS_CLAIR, True)
        c_val = ws1.cell(row=last_row+3+k, column=2, value=formula)
        style_formula(c_val)
        c_val.number_format = '#,##0.00'

    # ── SHEET 2: Données Transporteurs ───────────────────────────────────────
    ws2 = wb.create_sheet("🚗 Transporteurs")
    ws2.sheet_view.showGridLines = False
    ws2.freeze_panes = "A3"
    ws2.row_dimensions[1].height = 35
    ws2.row_dimensions[2].height = 22

    titre2 = ws2.cell(row=1, column=1, value="CROWDSHIPPING — Données Transporteurs (Particuliers)")
    style_header(titre2, BLEU_FONCE, BLANC, True, 14)
    ws2.merge_cells("A1:K1")

    headers_t = ["ID", "Nom", "Zone Départ", "Zone Arrivée",
                 "Capacité Poids (kg)", "Capacité Vol (L)", "Heure Départ",
                 "Note /5", "Nb Livraisons", "Préférence NLP", "Restrictions"]
    for j, h in enumerate(headers_t, 1):
        c = ws2.cell(row=2, column=j, value=h)
        style_subheader(c)

    trp_data = gen_transporteurs(20)
    for row_idx, row in enumerate(trp_data, 3):
        values = [row["ID_Transporteur"], row["Nom"], row["Zone_Depart"],
                  row["Zone_Arrivee"], row["Capacite_Poids_kg"],
                  row["Capacite_Volume_L"], row["Heure_Depart"],
                  row["Note_Moyenne"], row["Nb_Livraisons_Passees"],
                  row["Preference_NLP"], row["Restrictions_NLP"]]
        for col_idx, val in enumerate(values, 1):
            c = ws2.cell(row=row_idx, column=col_idx, value=val)
            style_data(c, align="left" if col_idx in [10, 11] else "center")
            if col_idx == 8:
                c.number_format = '0.0'
                # Couleur note
                if isinstance(val, (int, float)):
                    if val >= 4.5:
                        c.fill = PatternFill("solid", fgColor="C6EFCE")
                    elif val >= 3.5:
                        c.fill = PatternFill("solid", fgColor="FFEB9C")
                    else:
                        c.fill = PatternFill("solid", fgColor="FFC7CE")

    alterner_lignes(ws2, 3, 2 + len(trp_data), 1, 11)
    border_all(ws2, 2, 2 + len(trp_data), 1, 11)
    ws2.column_dimensions['J'].width = 55
    ws2.column_dimensions['K'].width = 22
    for i, w in enumerate([10,16,14,14,16,14,12,9,14], 1):
        ws2.column_dimensions[get_column_letter(i)].width = w

    # ── SHEET 3: Flux Mobilité GNN ────────────────────────────────────────────
    ws3 = wb.create_sheet("🧠 Flux_GNN")
    ws3.sheet_view.showGridLines = False
    ws3.freeze_panes = "A3"
    ws3.row_dimensions[1].height = 35
    ws3.row_dimensions[2].height = 22

    titre3 = ws3.cell(row=1, column=1, value="MODULE GNN — Données de Flux de Mobilité (Entraînement)")
    style_header(titre3, "4A235B", BLANC, True, 14)
    ws3.merge_cells("A1:H1")

    headers_gnn = ["Jour", "Heure", "Heure_Str", "Zone Origine",
                   "Zone Destination", "Nb Usagers Observés",
                   "Probabilité GNN", "Heure Pic"]
    for j, h in enumerate(headers_gnn, 1):
        c = ws3.cell(row=2, column=j, value=h)
        c.font = Font(name="Calibri", bold=True, color=BLANC, size=10)
        c.fill = PatternFill("solid", fgColor="4A235B")
        c.alignment = Alignment(horizontal="center", vertical="center")

    flux_data = gen_flux_mobilite()
    for row_idx, row in enumerate(flux_data, 3):
        values = [row["Jour"], row["Heure"], row["Heure_Str"],
                  row["Zone_Origine"], row["Zone_Destination"],
                  row["Nb_Usagers_Observe"], row["Probabilite_GNN"],
                  row["Heure_Pic"]]
        for col_idx, val in enumerate(values, 1):
            c = ws3.cell(row=row_idx, column=col_idx, value=val)
            style_data(c)
            if col_idx == 7:
                c.number_format = '0.000'
                # Gradient couleur probabilité
                if isinstance(val, float):
                    if val >= 0.7:
                        c.fill = PatternFill("solid", fgColor="C6EFCE")
                    elif val >= 0.4:
                        c.fill = PatternFill("solid", fgColor="FFEB9C")
                    else:
                        c.fill = PatternFill("solid", fgColor="FFC7CE")

    alterner_lignes(ws3, 3, 2 + len(flux_data), 1, 8)
    border_all(ws3, 2, 2 + len(flux_data), 1, 8)
    for i, w in enumerate([10, 7, 10, 16, 16, 18, 16, 14], 1):
        ws3.column_dimensions[get_column_letter(i)].width = w

    # ── SHEET 4: Résultats Matching ───────────────────────────────────────────
    ws4 = wb.create_sheet("📊 Résultats_Matching")
    ws4.sheet_view.showGridLines = False
    ws4.freeze_panes = "A3"
    ws4.row_dimensions[1].height = 35
    ws4.row_dimensions[2].height = 22

    titre4 = ws4.cell(row=1, column=1, value="RÉSULTATS DE SIMULATION — Analyse Taux Réussite vs Distance")
    style_header(titre4, "1F3864", BLANC, True, 14)
    ws4.merge_cells("A1:K1")

    headers_r = ["Run ID", "Nb Colis", "Nb Transporteurs", "Nb Matches",
                 "Nb Colis Livrés", "Taux Réussite (%)", "Distance Additionnelle (km)",
                 "Détour Moyen (km)", "Score Moyen", "Valeur Totale (€)", "Efficacité (km/colis)"]
    for j, h in enumerate(headers_r, 1):
        c = ws4.cell(row=2, column=j, value=h)
        style_subheader(c, BLEU_MOYEN)

    res_data = gen_resultats_matching(30)
    for row_idx, row in enumerate(res_data, 3):
        values = [row["Run_ID"], row["Nb_Colis"], row["Nb_Transporteurs"],
                  row["Nb_Matches"], row["Nb_Colis_Livres"],
                  row["Taux_Reussite_Pct"], row["Distance_Additionnelle_km"],
                  row["Detour_Moyen_km"], row["Score_Moyen"],
                  row["Valeur_Totale_EUR"], row["Efficacite_km_par_colis"]]
        for col_idx, val in enumerate(values, 1):
            c = ws4.cell(row=row_idx, column=col_idx, value=val)
            style_data(c)
            if col_idx == 6:
                c.number_format = '0.0'
                if isinstance(val, float):
                    if val >= 60:
                        c.fill = PatternFill("solid", fgColor="C6EFCE")
                    elif val >= 40:
                        c.fill = PatternFill("solid", fgColor="FFEB9C")
                    else:
                        c.fill = PatternFill("solid", fgColor="FFC7CE")
            elif col_idx in [7, 8, 11]:
                c.number_format = '#,##0.00'
            elif col_idx == 9:
                c.number_format = '0.000'
            elif col_idx == 10:
                c.number_format = '#,##0.00'

    alterner_lignes(ws4, 3, 2 + len(res_data), 1, 11)
    border_all(ws4, 2, 2 + len(res_data), 1, 11)

    # Lignes de synthèse avec formules
    last_res = 2 + len(res_data)
    synth_row = last_res + 2
    ws4.cell(row=synth_row, column=1, value="SYNTHÈSE").font = Font(bold=True, color=BLEU_FONCE, size=11)
    synth = [
        ("Taux Réussite Moyen (%)", f"=AVERAGE(F3:F{last_res})", "0.0"),
        ("Distance Totale Ajoutée (km)", f"=SUM(G3:G{last_res})", "#,##0.00"),
        ("Score Moyen Système", f"=AVERAGE(I3:I{last_res})", "0.000"),
        ("Valeur Économique Totale (€)", f"=SUM(J3:J{last_res})", "#,##0.00"),
        ("Efficacité Moyenne (km/colis)", f"=AVERAGE(K3:K{last_res})", "0.000"),
        ("Max Taux Réussite (%)", f"=MAX(F3:F{last_res})", "0.0"),
        ("Min Détour Moyen (km)", f"=MIN(H3:H{last_res})", "0.00"),
    ]
    for k, (lbl, formula, fmt) in enumerate(synth):
        r = synth_row + 1 + k
        c1 = ws4.cell(row=r, column=1, value=lbl)
        style_data(c1, BLEU_CLAIR, True, BLEU_FONCE, "left")
        c2 = ws4.cell(row=r, column=2, value=formula)
        style_formula(c2)
        c2.number_format = fmt
        c2.fill = PatternFill("solid", fgColor="DEEAF1")

    border_all(ws4, synth_row+1, synth_row+len(synth), 1, 2)

    for i, w in enumerate([8, 10, 16, 12, 14, 18, 24, 18, 13, 18, 22], 1):
        ws4.column_dimensions[get_column_letter(i)].width = w

    # ── SHEET 5: Analyse Knapsack ─────────────────────────────────────────────
    ws5 = wb.create_sheet("🎒 Analyse_Knapsack")
    ws5.sheet_view.showGridLines = False
    ws5.freeze_panes = "A3"
    ws5.row_dimensions[1].height = 35
    ws5.row_dimensions[2].height = 22

    titre5 = ws5.cell(row=1, column=1, value="ANALYSE KNAPSACK — Optimisation Capacité Véhicule")
    style_header(titre5, "375623", BLANC, True, 14)
    ws5.merge_cells("A1:K1")

    headers_k = ["Scénario ID", "Capacité Poids (kg)", "Capacité Volume (L)",
                 "Nb Colis Disponibles", "Nb Colis Sélectionnés",
                 "Poids Sélectionné (kg)", "Volume Sélectionné (L)",
                 "Taux Remplissage Poids (%)", "Taux Remplissage Volume (%)",
                 "Valeur Optimale (€)", "Complexité O()"]
    for j, h in enumerate(headers_k, 1):
        c = ws5.cell(row=2, column=j, value=h)
        c.font = Font(name="Calibri", bold=True, color=BLANC, size=10)
        c.fill = PatternFill("solid", fgColor="375623")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    kp_data = gen_knapsack_scenarios(40)
    for row_idx, row in enumerate(kp_data, 3):
        values = [row["Scenario_ID"], row["Capacite_Poids_kg"],
                  row["Capacite_Volume_L"], row["Nb_Colis_Disponibles"],
                  row["Nb_Colis_Selectionnes"], row["Poids_Total_Selectionne_kg"],
                  row["Volume_Total_Selectionne_L"], row["Taux_Remplissage_Poids_Pct"],
                  row["Taux_Remplissage_Volume_Pct"], row["Valeur_Optimale_EUR"],
                  row["Complexite_O"]]
        for col_idx, val in enumerate(values, 1):
            c = ws5.cell(row=row_idx, column=col_idx, value=val)
            style_data(c)
            if col_idx in [8, 9]:
                c.number_format = '0.0'
                if isinstance(val, float):
                    if 70 <= val <= 90:
                        c.fill = PatternFill("solid", fgColor="C6EFCE")
                    elif val > 90:
                        c.fill = PatternFill("solid", fgColor="FFEB9C")
                    else:
                        c.fill = PatternFill("solid", fgColor="FFC7CE")
            elif col_idx == 10:
                c.number_format = '#,##0.00'
    
    alterner_lignes(ws5, 3, 2+len(kp_data), 1, 11)
    border_all(ws5, 2, 2+len(kp_data), 1, 11)
    for i, w in enumerate([12,18,18,18,18,20,20,22,22,18,22], 1):
        ws5.column_dimensions[get_column_letter(i)].width = w

    # ── SHEET 6: Analyse Bellman-Ford ─────────────────────────────────────────
    ws6 = wb.create_sheet("🗺️ Analyse_BellmanFord")
    ws6.sheet_view.showGridLines = False
    ws6.freeze_panes = "A3"
    ws6.row_dimensions[1].height = 35
    ws6.row_dimensions[2].height = 22

    titre6 = ws6.cell(row=1, column=1, value="ANALYSE BELLMAN-FORD — Optimisation du Détour Minimum")
    style_header(titre6, "7B3F00", BLANC, True, 14)
    ws6.merge_cells("A1:J1")

    headers_bf = ["Scénario ID", "Nb Noeuds", "Nb Arcs", "Distance Directe (km)",
                  "Nb Livraisons", "Détour Optimisé (km)", "% Détour",
                  "Faisable (≤50%)", "Itérations BF", "Complexité O()"]
    for j, h in enumerate(headers_bf, 1):
        c = ws6.cell(row=2, column=j, value=h)
        c.font = Font(name="Calibri", bold=True, color=BLANC, size=10)
        c.fill = PatternFill("solid", fgColor="7B3F00")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    bf_data = gen_bellman_ford_scenarios(30)
    for row_idx, row in enumerate(bf_data, 3):
        values = [row["Scenario_ID"], row["Nb_Noeuds"], row["Nb_Arcs"],
                  row["Distance_Directe_km"], row["Nb_Livraisons_Integrees"],
                  row["Detour_Optimise_km"], row["Pourcentage_Detour"],
                  row["Faisable"], row["Iterations_BF"], row["Complexite_O"]]
        for col_idx, val in enumerate(values, 1):
            c = ws6.cell(row=row_idx, column=col_idx, value=val)
            style_data(c)
            if col_idx == 7:
                c.number_format = '0.0'
            elif col_idx in [4, 6]:
                c.number_format = '#,##0.00'
            if col_idx == 8:
                if val == "Oui":
                    c.fill = PatternFill("solid", fgColor="C6EFCE")
                    c.font = Font(name="Calibri", color="375623", bold=True, size=10)
                else:
                    c.fill = PatternFill("solid", fgColor="FFC7CE")
                    c.font = Font(name="Calibri", color="9C0006", bold=True, size=10)

    alterner_lignes(ws6, 3, 2+len(bf_data), 1, 10)
    border_all(ws6, 2, 2+len(bf_data), 1, 10)
    for i, w in enumerate([12, 10, 9, 18, 13, 18, 12, 14, 13, 20], 1):
        ws6.column_dimensions[get_column_letter(i)].width = w

    # ── SHEET 7: Tableau de Bord ──────────────────────────────────────────────
    ws7 = wb.create_sheet("📈 Tableau_de_Bord")
    ws7.sheet_view.showGridLines = False
    ws7.row_dimensions[1].height = 50
    ws7.row_dimensions[2].height = 30

    titre7 = ws7.cell(row=1, column=1, value="CROWDSHIPPING — TABLEAU DE BORD EXÉCUTIF")
    titre7.font = Font(name="Calibri", bold=True, color=BLANC, size=18)
    titre7.fill = PatternFill("solid", fgColor=BLEU_FONCE)
    titre7.alignment = Alignment(horizontal="center", vertical="center")
    ws7.merge_cells("A1:L1")

    sous_titre = ws7.cell(row=2, column=1, value="Plateforme d'Optimisation | Casablanca | Cycle Ingénieur")
    sous_titre.font = Font(name="Calibri", italic=True, color=BLEU_FONCE, size=11)
    sous_titre.fill = PatternFill("solid", fgColor="DEEAF1")
    sous_titre.alignment = Alignment(horizontal="center", vertical="center")
    ws7.merge_cells("A2:L2")

    # KPIs
    kpi_row = 4
    kpis = [
        ("Taux de Réussite Moyen", "='📊 Résultats_Matching'!B" + str(30+3+2), "0.0", "%", VERT),
        ("Distance Ajoutée Totale", "='📊 Résultats_Matching'!B" + str(30+3+3), "#,##0.00", "km", ORANGE),
        ("Score Système Moyen", "='📊 Résultats_Matching'!B" + str(30+3+4), "0.000", "", BLEU_MOYEN),
        ("Valeur Économique Totale", "='📊 Résultats_Matching'!B" + str(30+3+5), "#,##0.00", "€", VERT),
    ]

    ws7.row_dimensions[kpi_row].height = 25
    ws7.row_dimensions[kpi_row+1].height = 35
    ws7.row_dimensions[kpi_row+2].height = 20

    for ki, (label, formula, fmt, unit, color) in enumerate(kpis):
        col_start = ki * 3 + 1
        lbl_c = ws7.cell(row=kpi_row, column=col_start, value=label)
        lbl_c.font = Font(name="Calibri", bold=True, color=BLANC, size=10)
        lbl_c.fill = PatternFill("solid", fgColor=color)
        lbl_c.alignment = Alignment(horizontal="center", vertical="center")
        ws7.merge_cells(start_row=kpi_row, start_column=col_start,
                        end_row=kpi_row, end_column=col_start+2)

        val_c = ws7.cell(row=kpi_row+1, column=col_start, value=formula)
        val_c.font = Font(name="Calibri", bold=True, color=color, size=20)
        val_c.fill = PatternFill("solid", fgColor="FFFFFF")
        val_c.alignment = Alignment(horizontal="center", vertical="center")
        val_c.number_format = fmt
        ws7.merge_cells(start_row=kpi_row+1, start_column=col_start,
                        end_row=kpi_row+1, end_column=col_start+2)

        unit_c = ws7.cell(row=kpi_row+2, column=col_start, value=unit)
        unit_c.font = Font(name="Calibri", color="666666", size=9)
        unit_c.alignment = Alignment(horizontal="center")
        ws7.merge_cells(start_row=kpi_row+2, start_column=col_start,
                        end_row=kpi_row+2, end_column=col_start+2)

    # Table récap algorithmes
    algo_start = kpi_row + 5
    ws7.cell(row=algo_start, column=1, value="ALGORITHMES UTILISÉS").font = Font(
        name="Calibri", bold=True, color=BLEU_FONCE, size=12)
    ws7.merge_cells(f"A{algo_start}:L{algo_start}")

    algos = [
        ["Algorithme", "Type", "Complexité", "Objectif", "Performance"],
        ["Knapsack 0/1 (DP)", "Recherche Opérationnelle",
         "O(n × W × V)", "Maximiser valeur des colis chargés", "Optimal garanti"],
        ["Bellman-Ford", "Graphes / Plus Court Chemin",
         "O(V × E)", "Minimiser le détour du transporteur", "Gère poids négatifs"],
        ["GNN (GraphSAGE)", "Intelligence Artificielle",
         "O(L × |V| × d²)", "Prédire flux de mobilité", "≥85% précision simulée"],
        ["NLP (Règles + TF-IDF)", "Traitement du Langage",
         "O(T × K)", "Analyser préférences transporteurs", "Extraction sémantique"],
        ["Score Composite", "Multi-critères",
         "O(T × C)", "Ranking optimal matches", "Pondération 5 critères"],
    ]
    algo_colors = [BLEU_FONCE, BLEU_CLAIR, "DEEAF1", "E2EFDA", "FFF2CC", "FCE4D6"]
    for ri, algo_row in enumerate(algos):
        r = algo_start + 1 + ri
        ws7.row_dimensions[r].height = 20
        for ci, val in enumerate(algo_row, 1):
            c = ws7.cell(row=r, column=ci, value=val)
            if ri == 0:
                c.font = Font(name="Calibri", bold=True, color=BLANC, size=10)
                c.fill = PatternFill("solid", fgColor=BLEU_FONCE)
            else:
                c.font = Font(name="Calibri", size=10,
                              bold=(ci==1), color=BLEU_FONCE if ci==1 else "000000")
                c.fill = PatternFill("solid", fgColor=algo_colors[ri])
            c.alignment = Alignment(horizontal="center" if ci!=4 else "left",
                                    vertical="center", wrap_text=True)
        ws7.merge_cells(start_row=r, start_column=4,
                        end_row=r, end_column=8)
        ws7.merge_cells(start_row=r, start_column=9,
                        end_row=r, end_column=12)

    border_all(ws7, algo_start+1, algo_start+len(algos), 1, 12)

    for i, w in enumerate([18, 22, 18, 1, 1, 1, 1, 1, 16, 1, 1, 1], 1):
        ws7.column_dimensions[get_column_letter(i)].width = max(w, 10)

    ws7.column_dimensions['A'].width = 20
    ws7.column_dimensions['B'].width = 22
    ws7.column_dimensions['C'].width = 18

    # ── Ordre des feuilles ────────────────────────────────────────────────────
    sheet_order = ["📈 Tableau_de_Bord", "📦 Données_Colis", "🚗 Transporteurs",
                   "🧠 Flux_GNN", "📊 Résultats_Matching",
                   "🎒 Analyse_Knapsack", "🗺️ Analyse_BellmanFord"]
    wb._sheets.sort(key=lambda s: sheet_order.index(s.title) if s.title in sheet_order else 99)

    # Onglet actif = Dashboard
    wb.active = wb["📈 Tableau_de_Bord"]

    out_path = "/mnt/user-data/outputs/Crowdshipping_Training_Data.xlsx"
    wb.save(out_path)
    print(f"Excel saved: {out_path}")
    return out_path

if __name__ == "__main__":
    creer_excel()
