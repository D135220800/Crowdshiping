"""
Crowdshipping - Problème du Sac à Dos (Knapsack Problem)
Assigne les colis aux véhicules selon l'espace disponible dans le coffre.
Approche: 0/1 Knapsack dynamique + Branch-and-Bound pour cas multi-véhicules
"""
import numpy as np
from dataclasses import dataclass
from typing import List, Tuple, Dict


@dataclass
class Colis:
    id: str
    poids: float       # kg
    volume: float      # litres
    priorite: int      # 1=urgent, 2=normal, 3=flexible
    valeur: float      # valeur de livraison (€)
    deadline: str      # heure limite
    origine: Tuple[float, float]   # (lat, lon)
    destination: Tuple[float, float]


@dataclass
class Vehicule:
    id: str
    capacite_poids: float   # kg
    capacite_volume: float  # litres
    trajet_origine: Tuple[float, float]
    trajet_destination: Tuple[float, float]
    heure_depart: str
    preferences: List[str]  # ex: ["no_food", "fragile_ok"]


def knapsack_01(colis: List[Colis], vehicule: Vehicule) -> Tuple[List[Colis], float]:
    """
    Résoud le problème du sac à dos 0/1 par programmation dynamique.
    Contrainte double: poids ET volume.
    Retourne la sélection optimale de colis et la valeur totale.
    """
    n = len(colis)
    W = int(vehicule.capacite_poids * 10)   # discrétisation x10 pour précision
    V = int(vehicule.capacite_volume * 10)

    # Table DP 3D: [nb_colis][poids_max][volume_max]
    # Optimisation mémoire: on utilise 2 couches (i et i-1)
    dp = np.zeros((W + 1, V + 1), dtype=np.float64)

    # Tableaux de backtracking
    keep = np.zeros((n, W + 1, V + 1), dtype=bool)

    for i, c in enumerate(colis):
        # Score combiné: valeur * facteur_priorité / poids
        facteur_priorite = {1: 3.0, 2: 1.5, 3: 1.0}.get(c.priorite, 1.0)
        score = c.valeur * facteur_priorite

        w_c = int(c.poids * 10)
        v_c = int(c.volume * 10)

        new_dp = dp.copy()
        for w in range(w_c, W + 1):
            for v in range(v_c, V + 1):
                val_avec = dp[w - w_c][v - v_c] + score
                if val_avec > new_dp[w][v]:
                    new_dp[w][v] = val_avec
                    keep[i][w][v] = True
        dp = new_dp

    # Backtracking pour retrouver les colis sélectionnés
    selected = []
    w, v = W, V
    for i in range(n - 1, -1, -1):
        if keep[i][w][v]:
            selected.append(colis[i])
            w_c = int(colis[i].poids * 10)
            v_c = int(colis[i].volume * 10)
            w -= w_c
            v -= v_c

    valeur_totale = dp[W][V]
    return selected[::-1], valeur_totale


def multi_vehicule_assignment(colis_list: List[Colis],
                               vehicules: List[Vehicule]) -> Dict[str, List[Colis]]:
    """
    Assigne les colis à plusieurs véhicules (greedy + knapsack itératif).
    Stratégie: tri par score, puis knapsack par véhicule.
    """
    assignment = {v.id: [] for v in vehicules}
    colis_restants = list(colis_list)

    # Trier les véhicules par capacité décroissante
    vehicules_tries = sorted(vehicules,
                              key=lambda v: v.capacite_volume + v.capacite_poids,
                              reverse=True)

    for vehicule in vehicules_tries:
        if not colis_restants:
            break

        # Filtrer colis compatibles avec les préférences du véhicule
        colis_compatibles = _filtrer_preferences(colis_restants, vehicule)

        if colis_compatibles:
            selectionnes, _ = knapsack_01(colis_compatibles, vehicule)
            assignment[vehicule.id] = selectionnes
            ids_selectionnes = {c.id for c in selectionnes}
            colis_restants = [c for c in colis_restants if c.id not in ids_selectionnes]

    return assignment


def _filtrer_preferences(colis: List[Colis], vehicule: Vehicule) -> List[Colis]:
    """Filtre les colis selon les préférences NLP du transporteur."""
    compatibles = []
    for c in colis:
        # Ici, les tags seraient issus du module NLP
        compatible = True
        if "no_food" in vehicule.preferences and hasattr(c, 'tags'):
            if "nourriture" in getattr(c, 'tags', []):
                compatible = False
        compatibles.append(c) if compatible else None
    return compatibles


def calculer_taux_remplissage(colis: List[Colis], vehicule: Vehicule) -> Dict:
    """Calcule les métriques de remplissage du véhicule."""
    poids_total = sum(c.poids for c in colis)
    volume_total = sum(c.volume for c in colis)
    return {
        "taux_poids": poids_total / vehicule.capacite_poids * 100,
        "taux_volume": volume_total / vehicule.capacite_volume * 100,
        "nb_colis": len(colis),
        "poids_total_kg": poids_total,
        "volume_total_L": volume_total
    }
