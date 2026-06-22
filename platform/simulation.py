"""
Crowdshipping - Simulation principale
Génère des données réalistes et exécute le système complet.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import random
import math
from typing import List, Dict, Tuple

from algorithms.knapsack import Colis, Vehicule
from algorithms.bellman_ford import Noeud, haversine
from ai_modules.nlp_preferences import EXEMPLES_PREFERENCES
from platform.matching_engine import (PlatformeMatching, Transporteur,
                                       DemandeExpedition, Match)

random.seed(42)
np.random.seed(42)

# ─── Ville simulée: Casablanca (zones principales) ──────────────────────────
ZONES_VILLE = [
    Noeud(0, "Maarif",        33.5731, -7.6298, False),
    Noeud(1, "Ain Diab",      33.5882, -7.6714, False),
    Noeud(2, "Hay Hassani",   33.5500, -7.6700, False),
    Noeud(3, "Sidi Bernoussi",33.6000, -7.5300, False),
    Noeud(4, "Derb Sultan",   33.5800, -7.6100, False),
    Noeud(5, "Anfa",          33.5950, -7.6550, False),
    Noeud(6, "Bernoussi",     33.6100, -7.5400, False),
    Noeud(7, "Oasis",         33.5620, -7.6000, False),
    Noeud(8, "Bouskoura",     33.4950, -7.6350, False),
    Noeud(9, "Sidi Maarouf",  33.5400, -7.6600, False),
    Noeud(10,"Casa Port",     33.5980, -7.6200, True),
    Noeud(11,"Hay Mohammadi", 33.5860, -7.5930, False),
    Noeud(12,"Oulfa",         33.5450, -7.6800, False),
    Noeud(13,"Sbata",         33.5700, -7.5800, False),
    Noeud(14,"Raha",          33.6200, -7.5700, False),
]

TAGS_POSSIBLES = [
    ["document"],
    ["electronique", "fragile"],
    ["nourriture"],
    ["volumineux"],
    ["fragile"],
    ["medicament"],
    ["document", "fragile"],
    ["electronique"],
    [],
    ["volumineux", "fragile"],
]

PREFERENCES_NLP = [
    "Ne transporte pas de nourriture, disponible le matin entre 7h et 9h",
    "OK pour fragile et electronique, surtout pas d animaux ni medicament",
    "Pas de produits dangereux, disponible apres 17h, banlieue",
    "Accepte tout sauf volumineux, disponible toute la journee",
    "Documents et courrier uniquement, entre 12h et 14h, centre",
    "Fragile OK avec precaution, pas de nourriture perisable",
    "Transport standard, disponible matin, pas de fragile ni volumineux",
    "Electronique OK, medicament OK, disponible entre 8h et 18h",
    "Pas de nourriture ni medicament, documents preferes, soir",
    "Tout type de colis, toute la journee, centre-ville et banlieue",
]

def generer_colis(n: int = 30) -> List[Colis]:
    """Génère N colis réalistes pour Casablanca."""
    colis_list = []
    for i in range(n):
        orig_idx = random.randint(0, len(ZONES_VILLE)-1)
        dest_idx = random.randint(0, len(ZONES_VILLE)-1)
        while dest_idx == orig_idx:
            dest_idx = random.randint(0, len(ZONES_VILLE)-1)

        o = ZONES_VILLE[orig_idx]
        d = ZONES_VILLE[dest_idx]

        poids = round(random.uniform(0.2, 15.0), 1)
        volume = round(random.uniform(0.5, 40.0), 1)
        priorite = random.choices([1, 2, 3], weights=[0.2, 0.5, 0.3])[0]
        valeur = round(random.uniform(3.0, 25.0), 2)

        heures = [7.5, 8.0, 8.5, 9.0, 12.0, 13.0, 17.5, 18.0]
        deadline = f"{random.choice(heures):.1f}h"

        # Utiliser exactement les coordonnées des noeuds de la carte
        colis_list.append(Colis(
            id=f"PKG-{i+1:03d}",
            poids=poids,
            volume=volume,
            priorite=priorite,
            valeur=valeur,
            deadline=deadline,
            origine=(o.lat, o.lon),    # coordonnées exactes du noeud
            destination=(d.lat, d.lon)  # coordonnées exactes du noeud
        ))
    return colis_list

def generer_demandes(colis_list: List[Colis]) -> List[DemandeExpedition]:
    """Crée les demandes d'expédition avec tags NLP."""
    demandes = []
    zones = [n.nom for n in ZONES_VILLE]
    for c in colis_list:
        tags = random.choice(TAGS_POSSIBLES)
        zone = random.choice(zones)
        heure = random.choice([7.5, 8.0, 8.5, 9.0, 12.0, 17.5, 18.0])
        prix = round(random.uniform(2.5, 15.0), 2)
        demandes.append(DemandeExpedition(
            colis=c,
            tags=list(tags),
            zone_pickup=zone,
            heure_souhaitee=heure,
            prix_propose=prix
        ))
    return demandes

# Routes optimales domicile-travail (longues traversées = plus de livraisons possibles)
ROUTES_OPTIMALES = [
    (2, 6),   (6, 2),   (6, 12),  (12, 6),
    (3, 2),   (2, 3),   (6, 9),   (14, 9),
    (3, 12),  (14, 2),
]

def generer_transporteurs(n: int = 10) -> List[Transporteur]:
    """Génère N transporteurs avec véhicules et préférences."""
    transporteurs = []
    for i in range(n):
        route = ROUTES_OPTIMALES[i % len(ROUTES_OPTIMALES)]
        orig_idx, dest_idx = route
        o = ZONES_VILLE[orig_idx]
        d = ZONES_VILLE[dest_idx]

        cap_poids = random.choice([15, 25, 40, 60, 80])
        cap_vol = random.choice([30, 50, 80, 120, 200])

        vehicule = Vehicule(
            id=f"VEH-{i+1:02d}",
            capacite_poids=float(cap_poids),
            capacite_volume=float(cap_vol),
            trajet_origine=(o.lat, o.lon),
            trajet_destination=(d.lat, d.lon),
            heure_depart=f"{random.choice([7,8,9,12,17,18])}:00",
            preferences=[]
        )

        pref_texte = PREFERENCES_NLP[i % len(PREFERENCES_NLP)]
        note = round(random.uniform(3.0, 5.0), 1)
        nb_livraisons = random.randint(0, 150)

        transporteurs.append(Transporteur(
            id=f"TRP-{i+1:02d}",
            nom=f"Transporteur_{i+1}",
            vehicule=vehicule,
            preference_texte=pref_texte,
            note_moyenne=note,
            nb_livraisons_passees=nb_livraisons
        ))
    return transporteurs

def executer_simulation(nb_colis: int = 30,
                         nb_transporteurs: int = 10) -> Dict:
    """Exécute la simulation complète et retourne les résultats."""
    print(f"\n{'='*60}")
    print("  CROWDSHIPPING - SIMULATION COMPLÈTE")
    print(f"  {nb_colis} colis | {nb_transporteurs} transporteurs")
    print(f"{'='*60}\n")

    # Génération des données
    colis_list = generer_colis(nb_colis)
    demandes = generer_demandes(colis_list)
    transporteurs = generer_transporteurs(nb_transporteurs)

    print(f"[1/4] Données générées: {nb_colis} colis, {nb_transporteurs} transporteurs")

    # Initialisation de la plateforme
    plateforme = PlatformeMatching()

    # Analyse NLP
    plateforme.preparer_transporteurs(transporteurs)
    print(f"[2/4] Analyse NLP des préférences: OK")

    # Matching
    print(f"[3/4] Lancement du matching (Knapsack + Bellman-Ford)...")
    matches = plateforme.trouver_matches(transporteurs, demandes, ZONES_VILLE)
    print(f"      → {len(matches)} matches trouvés")

    # Métriques
    perf = plateforme.analyser_performance(matches, nb_colis)
    print(f"[4/4] Analyse de performance:")
    print(f"      Taux de réussite: {perf['taux_reussite_pct']}%")
    print(f"      Distance additionnelle: {perf['distance_additionnelle_km']} km")
    print(f"      Détour moyen: {perf['detour_moyen_km']} km/match")
    print(f"      Valeur totale: {perf['valeur_totale_EUR']} €\n")

    return {
        "colis": colis_list,
        "demandes": demandes,
        "transporteurs": transporteurs,
        "matches": matches,
        "performance": perf,
        "zones": ZONES_VILLE
    }

if __name__ == "__main__":
    resultats = executer_simulation(30, 10)
