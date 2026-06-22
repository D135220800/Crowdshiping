"""
Crowdshipping - Plateforme de Matching Colis-Trajets
Orchestre les modules OR + IA pour un matching optimal.
Score composite: compatibilité + détour + remplissage + préférences NLP.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import math
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
from datetime import datetime

from algorithms.knapsack import Colis, Vehicule, knapsack_01, multi_vehicule_assignment
from algorithms.bellman_ford import (Noeud, Arc, construire_graphe,
                                      bellman_ford, calculer_detour, haversine)
from ai_modules.nlp_preferences import AnalyseurNLP, PreferenceAnalysee
from ai_modules.gnn_mobilite import GNNMobilite, NoeudMobilite


@dataclass
class Transporteur:
    id: str
    nom: str
    vehicule: Vehicule
    preference_texte: str           # texte libre NLP
    note_moyenne: float             # 0-5
    nb_livraisons_passees: int
    preference_analysee: Optional[PreferenceAnalysee] = None


@dataclass
class DemandeExpedition:
    colis: Colis
    tags: List[str] = field(default_factory=list)    # catégories NLP
    zone_pickup: str = "indifferent"
    heure_souhaitee: float = 9.0
    prix_propose: float = 5.0       # €


@dataclass
class Match:
    transporteur: Transporteur
    colis_assignes: List[DemandeExpedition]
    score_global: float
    detour_km: float
    detour_pct: float
    valeur_livraison: float
    faisable: bool
    details_score: Dict


class PlatformeMatching:
    """
    Plateforme centrale d'optimisation du crowdshipping.
    
    Pipeline de matching:
    1. Analyse NLP des préférences transporteurs
    2. Prédiction GNN des flux de mobilité
    3. Filtrage de compatibilité NLP
    4. Optimisation Knapsack (capacité véhicule)
    5. Optimisation Bellman-Ford (détour)
    6. Scoring composite et ranking des matches
    """

    POIDS_SCORE = {
        "compatibilite_nlp": 0.25,
        "remplissage_vehicule": 0.20,
        "minimisation_detour": 0.30,
        "fiabilite_transporteur": 0.15,
        "priorite_colis": 0.10,
    }

    MAX_DETOUR_PCT = 50.0  # 50% de détour maximum accepté (milieu urbain)

    def __init__(self):
        self.nlp = AnalyseurNLP()
        self.gnn = GNNMobilite()
        self.historique_matches = []

    def preparer_transporteurs(self, transporteurs: List[Transporteur]) -> None:
        """Analyse les préférences NLP de tous les transporteurs."""
        for t in transporteurs:
            t.preference_analysee = self.nlp.analyser(t.preference_texte)

    def calculer_compatibilite_nlp(self, transporteur: Transporteur,
                                    demande: DemandeExpedition) -> Dict:
        """Vérifie la compatibilité NLP transporteur-colis."""
        if not transporteur.preference_analysee:
            return {"compatible": True, "score_compatibilite": 0.5}

        return self.nlp.verifier_compatibilite(
            transporteur.preference_analysee,
            demande.tags,
            demande.heure_souhaitee,
            demande.zone_pickup
        )

    def calculer_score_remplissage(self, colis: List[Colis],
                                    vehicule: Vehicule) -> float:
        """Score de remplissage [0,1]: optimum à 75-85%."""
        poids_total = sum(c.poids for c in colis)
        volume_total = sum(c.volume for c in colis)
        taux_poids = poids_total / vehicule.capacite_poids
        taux_volume = volume_total / vehicule.capacite_volume
        taux_moy = (taux_poids + taux_volume) / 2
        # Score gaussien centré sur 0.80
        score = math.exp(-((taux_moy - 0.80) ** 2) / (2 * 0.15**2))
        return min(1.0, score)

    def calculer_score_detour(self, detour_pct: float) -> float:
        """Score détour: 1.0 si 0%, décroît linéairement jusqu'à 0.0 à 30%."""
        if detour_pct <= 0:
            return 1.0
        elif detour_pct >= self.MAX_DETOUR_PCT:
            return 0.0
        return 1.0 - (detour_pct / self.MAX_DETOUR_PCT)

    def calculer_score_fiabilite(self, transporteur: Transporteur) -> float:
        """Score fiabilité basé sur historique et note."""
        score_note = transporteur.note_moyenne / 5.0
        exp_factor = min(1.0, math.log1p(transporteur.nb_livraisons_passees) / 5.0)
        return 0.6 * score_note + 0.4 * exp_factor

    def calculer_score_priorite(self, demandes: List[DemandeExpedition]) -> float:
        """Score priorité: favorise les colis urgents."""
        if not demandes:
            return 0.0
        prio_scores = {1: 1.0, 2: 0.6, 3: 0.3}
        scores = [prio_scores.get(d.colis.priorite, 0.5) for d in demandes]
        return sum(scores) / len(scores)

    def scorer_match(self, transporteur: Transporteur,
                     demandes: List[DemandeExpedition],
                     detour_pct: float,
                     score_nlp: float) -> Tuple[float, Dict]:
        """Calcule le score composite d'un match."""
        colis_list = [d.colis for d in demandes]

        s_nlp = score_nlp
        s_remplissage = self.calculer_score_remplissage(colis_list, transporteur.vehicule)
        s_detour = self.calculer_score_detour(detour_pct)
        s_fiabilite = self.calculer_score_fiabilite(transporteur)
        s_priorite = self.calculer_score_priorite(demandes)

        p = self.POIDS_SCORE
        score_final = (
            p["compatibilite_nlp"] * s_nlp +
            p["remplissage_vehicule"] * s_remplissage +
            p["minimisation_detour"] * s_detour +
            p["fiabilite_transporteur"] * s_fiabilite +
            p["priorite_colis"] * s_priorite
        )

        details = {
            "nlp": round(s_nlp, 3),
            "remplissage": round(s_remplissage, 3),
            "detour": round(s_detour, 3),
            "fiabilite": round(s_fiabilite, 3),
            "priorite": round(s_priorite, 3),
            "final": round(score_final, 3)
        }

        return score_final, details

    def trouver_matches(self,
                         transporteurs: List[Transporteur],
                         demandes: List[DemandeExpedition],
                         noeuds_carte: List[Noeud]) -> List[Match]:
        """
        Algorithme principal de matching.
        Retourne la liste des matches optimaux ordonnés par score.
        """
        # 1. Analyse NLP
        self.preparer_transporteurs(transporteurs)

        # 2. Construire graphe routier
        arcs = construire_graphe(noeuds_carte)

        matches = []

        for transporteur in transporteurs:
            # 3. Filtrage NLP: demandes compatibles avec ce transporteur
            demandes_compatibles = []
            score_nlp_total = 0.0

            for demande in demandes:
                compat = self.calculer_compatibilite_nlp(transporteur, demande)
                if compat["compatible"]:
                    demandes_compatibles.append(demande)
                    score_nlp_total += compat["score_compatibilite"]

            if not demandes_compatibles:
                continue

            score_nlp_moy = score_nlp_total / len(demandes_compatibles)

            # 3b. Filtrage corridor géographique OD
            demandes_compatibles = self._filtrer_corridor(
                demandes_compatibles, noeuds_carte,
                transporteur.vehicule.trajet_origine,
                transporteur.vehicule.trajet_destination
            )
            if not demandes_compatibles:
                continue

            # 4. Knapsack: sélection des colis selon capacité véhicule
            colis_compatibles = [d.colis for d in demandes_compatibles]
            colis_selectionnes, _ = knapsack_01(colis_compatibles, transporteur.vehicule)
            ids_selectionnes = {c.id for c in colis_selectionnes}
            demandes_finales = [d for d in demandes_compatibles
                                 if d.colis.id in ids_selectionnes]

            if not demandes_finales:
                continue

            # 5. Bellman-Ford: calcul du détour optimal
            # Trouver les IDs des noeuds origine/destination du transporteur
            orig_id = self._trouver_noeud(noeuds_carte,
                                           transporteur.vehicule.trajet_origine)
            dest_id = self._trouver_noeud(noeuds_carte,
                                           transporteur.vehicule.trajet_destination)

            # Sélection gloutonne: ajouter colis un par un tant que détour faisable
            livraisons_acceptees = []
            detour_km = 0.0
            detour_pct = 0.0
            for d_fin in demandes_finales:
                pk_id = self._trouver_noeud(noeuds_carte, d_fin.colis.origine)
                dl_id = self._trouver_noeud(noeuds_carte, d_fin.colis.destination)
                candidat = livraisons_acceptees + [(pk_id, dl_id)]
                try:
                    res = calculer_detour(noeuds_carte, arcs,
                                          (orig_id, dest_id), candidat)
                    if res["faisable"]:
                        livraisons_acceptees = candidat
                        detour_km = res["detour_km"]
                        detour_pct = res["pourcentage_detour"]
                except Exception:
                    pass

            if not livraisons_acceptees:
                continue

            # Restreindre demandes_finales aux livraisons acceptées
            demandes_finales = demandes_finales[:len(livraisons_acceptees)]
            faisable = True

            # 6. Score composite
            valeur_totale = sum(d.prix_propose for d in demandes_finales)
            score, details = self.scorer_match(transporteur, demandes_finales,
                                               detour_pct, score_nlp_moy)

            matches.append(Match(
                transporteur=transporteur,
                colis_assignes=demandes_finales,
                score_global=score,
                detour_km=detour_km,
                detour_pct=detour_pct,
                valeur_livraison=valeur_totale,
                faisable=faisable,
                details_score=details
            ))

        # Trier par score décroissant
        matches.sort(key=lambda m: m.score_global, reverse=True)
        self.historique_matches.extend(matches)
        return matches

    def _trouver_noeud(self, noeuds: List[Noeud],
                        coords: Tuple[float, float]) -> int:
        """Trouve le noeud le plus proche des coordonnées données."""
        min_dist = float('inf')
        best_id = 0
        for i, n in enumerate(noeuds):
            dist = haversine(n.lat, n.lon, coords[0], coords[1])
            if dist < min_dist:
                min_dist = dist
                best_id = i
        return best_id

    def analyser_performance(self, matches: List[Match],
                              total_demandes: int) -> Dict:
        """Calcule les métriques de performance du système."""
        if not matches:
            return {"taux_reussite": 0, "nb_matches": 0}

        nb_colis_livres = sum(len(m.colis_assignes) for m in matches)
        taux_reussite = nb_colis_livres / max(1, total_demandes) * 100

        detours = [m.detour_km for m in matches if m.detour_km < 999]
        distance_additionnelle = sum(detours)

        valeur_totale = sum(m.valeur_livraison for m in matches)
        score_moy = sum(m.score_global for m in matches) / len(matches)

        return {
            "nb_demandes_total": total_demandes,
            "nb_colis_livres": nb_colis_livres,
            "taux_reussite_pct": round(taux_reussite, 1),
            "nb_matches": len(matches),
            "distance_additionnelle_km": round(distance_additionnelle, 2),
            "detour_moyen_km": round(sum(detours) / len(detours), 2) if detours else 0,
            "valeur_totale_EUR": round(valeur_totale, 2),
            "score_moyen": round(score_moy, 3),
            "efficacite_km_par_colis": round(
                distance_additionnelle / max(1, nb_colis_livres), 3)
        }

    def _filtrer_corridor(self,
                           demandes: List[DemandeExpedition],
                           noeuds: List[Noeud],
                           orig_coords: Tuple[float, float],
                           dest_coords: Tuple[float, float],
                           max_detour_pct: float = 50.0) -> List[DemandeExpedition]:
        """
        Filtre les demandes dont le pickup/delivery est dans le corridor OD
        du transporteur, basé sur une estimation haversine du détour.
        """
        direct = haversine(orig_coords[0], orig_coords[1],
                           dest_coords[0], dest_coords[1])
        if direct < 0.5:
            return demandes  # Trajet trop court: accepter tout

        compatibles = []
        for d in demandes:
            pk = d.colis.origine
            dl = d.colis.destination
            detour_est = (haversine(orig_coords[0], orig_coords[1], pk[0], pk[1]) +
                          haversine(pk[0], pk[1], dl[0], dl[1]) +
                          haversine(dl[0], dl[1], dest_coords[0], dest_coords[1]))
            pct = (detour_est - direct) / direct * 100
            if pct <= max_detour_pct:
                compatibles.append(d)
        return compatibles
