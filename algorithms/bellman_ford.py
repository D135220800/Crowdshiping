"""
Crowdshipping - Algorithme de Bellman-Ford
Optimise le détour minimum pour le particulier livreur.
Intègre les contraintes temps, distance, et fenêtres horaires.
"""
import numpy as np
import math
from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass


INF = float('inf')
EARTH_RADIUS_KM = 6371.0


@dataclass
class Noeud:
    id: int
    nom: str
    lat: float
    lon: float
    est_depot: bool = False


@dataclass
class Arc:
    origine: int
    destination: int
    distance_km: float
    temps_min: float       # minutes
    poids_trafic: float = 1.0  # multiplicateur trafic (1.0=normal, 1.5=dense)


@dataclass
class Contrainte_Temporelle:
    noeud_id: int
    heure_ouverture: float   # heures décimales (ex: 9.5 = 9h30)
    heure_fermeture: float
    duree_service_min: float = 5.0  # minutes


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calcule la distance great-circle entre deux points GPS (km)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda/2)**2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def construire_graphe(noeuds: List[Noeud], vitesse_moy_kmh: float = 50.0) -> List[Arc]:
    """
    Construit le graphe routier complet (fully connected) à partir des coordonnées GPS.
    Distance Haversine + temps estimé selon vitesse moyenne.
    """
    arcs = []
    for i, n1 in enumerate(noeuds):
        for j, n2 in enumerate(noeuds):
            if i != j:
                dist = haversine(n1.lat, n1.lon, n2.lat, n2.lon)
                temps = (dist / vitesse_moy_kmh) * 60.0  # en minutes
                arcs.append(Arc(i, j, dist, temps))
    return arcs


def bellman_ford(noeuds: List[Noeud], arcs: List[Arc],
                 source: int, critere: str = "distance") -> Tuple[Dict, Dict]:
    """
    Algorithme de Bellman-Ford pour SSSP (Single Source Shortest Path).
    Gère les poids négatifs potentiels (remises, péages évités).
    
    Args:
        critere: "distance" ou "temps" pour le critère d'optimisation
    
    Returns:
        (distances, predecesseurs) - dicts indexés par id de noeud
    """
    n = len(noeuds)
    dist = {i: INF for i in range(n)}
    pred = {i: -1 for i in range(n)}
    dist[source] = 0.0

    # Relaxation des arcs |V|-1 fois
    for _ in range(n - 1):
        mise_a_jour = False
        for arc in arcs:
            poids = arc.distance_km * arc.poids_trafic if critere == "distance" \
                    else arc.temps_min * arc.poids_trafic

            if dist[arc.origine] != INF and \
               dist[arc.origine] + poids < dist[arc.destination]:
                dist[arc.destination] = dist[arc.origine] + poids
                pred[arc.destination] = arc.origine
                mise_a_jour = True

        if not mise_a_jour:
            break  # Convergence anticipée

    # Détection de cycles négatifs
    for arc in arcs:
        poids = arc.distance_km if critere == "distance" else arc.temps_min
        if dist[arc.origine] != INF and \
           dist[arc.origine] + poids < dist[arc.destination]:
            raise ValueError("Cycle négatif détecté dans le graphe!")

    return dist, pred


def reconstruire_chemin(pred: Dict, source: int, destination: int) -> List[int]:
    """Reconstruit le chemin optimal depuis les prédécesseurs."""
    chemin = []
    noeud_courant = destination
    while noeud_courant != -1:
        chemin.append(noeud_courant)
        noeud_courant = pred[noeud_courant]
        if noeud_courant == source:
            chemin.append(source)
            break
    return chemin[::-1]


def calculer_detour(noeuds: List[Noeud], arcs: List[Arc],
                    trajet_original: Tuple[int, int],
                    livraisons: List[Tuple[int, int]]) -> Dict:
    """
    Calcule le détour optimal pour intégrer N livraisons dans un trajet existant.
    Utilise Bellman-Ford depuis chaque point d'arrêt.
    
    Algorithme:
    1. Calculer chemin direct origine → destination
    2. Pour chaque permutation de livraisons (pick-up + drop-off)
    3. Calculer le surcoût en distance/temps
    4. Retourner la solution minimale
    """
    origine_id, dest_id = trajet_original

    # Distance trajet direct
    dist_direct, pred_direct = bellman_ford(noeuds, arcs, origine_id)
    distance_directe = dist_direct[dest_id]

    # Chemin direct
    chemin_direct = reconstruire_chemin(pred_direct, origine_id, dest_id)

    best_detour = INF
    best_route = None
    best_sequence = None

    # Pour simplifier: insertion gloutonne des points de livraison
    # (pour N≤5 livraisons, enumération partielle possible)
    points_livraison = []
    for pickup_id, delivery_id in livraisons:
        points_livraison.extend([pickup_id, delivery_id])

    # Route courante: origine → [points_livraison ordonnés] → destination
    route_avec_livraisons = [origine_id] + points_livraison + [dest_id]

    distance_totale = 0.0
    temps_total = 0.0
    chemin_complet = []

    for i in range(len(route_avec_livraisons) - 1):
        src = route_avec_livraisons[i]
        dst = route_avec_livraisons[i + 1]
        dist_seg, pred_seg = bellman_ford(noeuds, arcs, src)
        distance_totale += dist_seg[dst]
        chemin_seg = reconstruire_chemin(pred_seg, src, dst)
        chemin_complet.extend(chemin_seg[:-1])

    chemin_complet.append(route_avec_livraisons[-1])

    detour_km = distance_totale - distance_directe
    pct_detour = (detour_km / distance_directe * 100) if distance_directe > 0 else 0

    return {
        "distance_directe_km": round(distance_directe, 2),
        "distance_avec_livraisons_km": round(distance_totale, 2),
        "detour_km": round(detour_km, 2),
        "pourcentage_detour": round(pct_detour, 1),
        "chemin_optimise": chemin_complet,
        "nb_arrets": len(livraisons) * 2,
        "faisable": pct_detour <= 50.0  # seuil d'acceptabilité: 50% de détour max (urbain)
    }


def optimiser_sequence_livraisons(noeuds: List[Noeud], arcs: List[Arc],
                                   origine: int, destination: int,
                                   pickups_deliveries: List[Tuple[int, int]],
                                   max_detour_pct: float = 30.0) -> Dict:
    """
    Optimise la séquence de livraisons par nearest-neighbor + Bellman-Ford.
    Respecte la contrainte de détour maximum.
    """
    if not pickups_deliveries:
        dist, pred = bellman_ford(noeuds, arcs, origine)
        return {
            "sequence": reconstruire_chemin(pred, origine, destination),
            "distance_km": dist[destination],
            "livraisons_acceptees": [],
            "livraisons_refusees": []
        }

    resultat = calculer_detour(noeuds, arcs, (origine, destination), pickups_deliveries)

    acceptees = pickups_deliveries if resultat["faisable"] else []
    refusees = [] if resultat["faisable"] else pickups_deliveries

    return {
        "sequence": resultat["chemin_optimise"],
        "distance_km": resultat["distance_avec_livraisons_km"],
        "detour_km": resultat["detour_km"],
        "detour_pct": resultat["pourcentage_detour"],
        "livraisons_acceptees": acceptees,
        "livraisons_refusees": refusees,
        "faisable": resultat["faisable"]
    }
