"""
Crowdshipping - Module GNN : Prédiction des flux de mobilité
Simule un Graph Neural Network pour prédire les habitudes domicile-travail.
Architecture: GraphSAGE simplifié + attention temporelle.
Référence: arXiv:1709.04875 (Hamilton et al. - Inductive Representation Learning)
"""
import numpy as np
from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass
import math


@dataclass
class NoeudMobilite:
    id: int
    nom: str
    lat: float
    lon: float
    type_zone: str          # "residentiel", "commercial", "industriel", "mixte"
    densite_population: int
    nb_emplois: int


@dataclass
class FluxObserve:
    origine_id: int
    destination_id: int
    heure: float           # heure décimale
    jour_semaine: int      # 0=Lundi, 6=Dimanche
    nb_usagers: int
    mode_transport: str    # "voiture", "velo", "transport_commun"


class GNNMobilite:
    """
    Graph Neural Network simplifié pour prédiction de flux de mobilité.
    
    Architecture:
    - Couche d'embedding nodal: caractéristiques zone → vecteur 16D
    - Couche d'agrégation message-passing (2 couches)
    - Couche temporelle: fenêtre glissante 24h → prédiction
    - Output: probabilité de flux entre deux zones pour une heure donnée
    
    Note: En production, utiliser PyTorch Geometric ou DGL avec données réelles.
    Ici, implémentation numpy pour démonstration et formation ingénieur.
    """

    def __init__(self, dim_embedding: int = 16, nb_couches: int = 2):
        self.dim_embedding = dim_embedding
        self.nb_couches = nb_couches
        self.poids_couches = []
        self.trained = False
        self._init_poids()

    def _init_poids(self):
        """Initialisation Xavier des matrices de poids."""
        np.random.seed(42)
        dim_input = 6  # [type_zone(OHE 4), log_densite, log_emplois]

        for couche in range(self.nb_couches):
            dim_in = dim_input if couche == 0 else self.dim_embedding
            # W_self: transformation noeud courant
            W_self = np.random.randn(dim_in, self.dim_embedding) * np.sqrt(2.0 / dim_in)
            # W_neigh: agrégation voisinage
            W_neigh = np.random.randn(dim_in, self.dim_embedding) * np.sqrt(2.0 / dim_in)
            self.poids_couches.append({"W_self": W_self, "W_neigh": W_neigh})

        # Couche de prédiction finale
        self.W_pred = np.random.randn(self.dim_embedding * 2 + 3, 1) * 0.1
        self.b_pred = np.zeros(1)

    def _encoder_noeud(self, noeud: NoeudMobilite) -> np.ndarray:
        """Encode les features d'un noeud en vecteur numérique."""
        types = {"residentiel": [1,0,0,0], "commercial": [0,1,0,0],
                 "industriel": [0,0,1,0], "mixte": [0,0,0,1]}
        ohe = types.get(noeud.type_zone, [0,0,0,1])
        log_densite = math.log1p(noeud.densite_population) / 10.0
        log_emplois = math.log1p(noeud.nb_emplois) / 10.0
        return np.array(ohe + [log_densite, log_emplois], dtype=np.float32)

    def _relu(self, x: np.ndarray) -> np.ndarray:
        return np.maximum(0, x)

    def _sigmoid(self, x: float) -> float:
        return 1.0 / (1.0 + math.exp(-x))

    def _message_passing(self, noeuds: List[NoeudMobilite],
                          matrice_adjacence: np.ndarray) -> np.ndarray:
        """
        Propagation de messages GraphSAGE.
        h_v^(k) = ReLU(W_self * h_v^(k-1) + W_neigh * MEAN(h_u^(k-1)))
        """
        # Encodage initial
        H = np.array([self._encoder_noeud(n) for n in noeuds], dtype=np.float32)

        for couche_idx in range(self.nb_couches):
            W_self = self.poids_couches[couche_idx]["W_self"]
            W_neigh = self.poids_couches[couche_idx]["W_neigh"]

            H_new = np.zeros((len(noeuds), self.dim_embedding), dtype=np.float32)
            for i in range(len(noeuds)):
                # Auto-transformation
                h_self = H[i] @ W_self

                # Agrégation voisinage (mean pooling)
                voisins = np.where(matrice_adjacence[i] > 0)[0]
                if len(voisins) > 0:
                    h_voisins = H[voisins].mean(axis=0) @ W_neigh
                else:
                    h_voisins = np.zeros(self.dim_embedding)

                H_new[i] = self._relu(h_self + h_voisins)

            # Normalisation L2
            normes = np.linalg.norm(H_new, axis=1, keepdims=True) + 1e-8
            H = H_new / normes

        return H

    def _encoder_temporel(self, heure: float, jour: int) -> np.ndarray:
        """Encode la composante temporelle avec encodage sinusoïdal."""
        # Periodicité journalière et hebdomadaire
        sin_heure = math.sin(2 * math.pi * heure / 24.0)
        cos_heure = math.cos(2 * math.pi * heure / 24.0)
        facteur_jour = 1.0 if jour < 5 else 0.3  # semaine vs weekend
        return np.array([sin_heure, cos_heure, facteur_jour], dtype=np.float32)

    def predire_flux(self, noeuds: List[NoeudMobilite],
                     matrice_adjacence: np.ndarray,
                     origine_id: int, destination_id: int,
                     heure: float, jour_semaine: int) -> Dict:
        """
        Prédit la probabilité et l'intensité d'un flux mobilité.
        
        Returns:
            dict avec probabilité flux, nb usagers estimé, confidence
        """
        # Embeddings GNN
        H = self._message_passing(noeuds, matrice_adjacence)

        # Feature de paire (origine, destination)
        h_od = np.concatenate([H[origine_id], H[destination_id]])

        # Feature temporelle
        h_temps = self._encoder_temporel(heure, jour_semaine)

        # Vecteur de prédiction complet
        h_complet = np.concatenate([h_od, h_temps])

        # Score de flux
        score = float(h_complet @ self.W_pred + self.b_pred)
        probabilite = self._sigmoid(score)

        # Estimation nb usagers (heuristique basée sur densité + probabilité)
        n1 = noeuds[origine_id]
        n2 = noeuds[destination_id]
        base_usagers = math.sqrt(n1.densite_population * n2.nb_emplois) / 100.0
        nb_usagers_estime = max(0, int(base_usagers * probabilite * 10))

        return {
            "probabilite_flux": round(probabilite, 3),
            "nb_usagers_estime": nb_usagers_estime,
            "embedding_score": round(score, 4),
            "heure_pic": self._detecter_heure_pic(heure, jour_semaine),
            "confidence": min(0.95, probabilite + 0.2) if probabilite > 0.5 else 0.3
        }

    def _detecter_heure_pic(self, heure: float, jour: int) -> str:
        """Détermine si l'heure est une heure de pointe."""
        if jour >= 5:
            return "weekend_creux"
        if 7.0 <= heure <= 9.5:
            return "matin_pointe"
        elif 11.5 <= heure <= 13.5:
            return "midi"
        elif 17.0 <= heure <= 19.5:
            return "soir_pointe"
        else:
            return "hors_pointe"

    def predire_flux_journalier(self, noeuds: List[NoeudMobilite],
                                 matrice_adjacence: np.ndarray,
                                 origine_id: int,
                                 destination_id: int,
                                 jour: int = 0) -> List[Dict]:
        """Prédit les flux pour toute une journée (tranches de 30min)."""
        resultats = []
        for h in range(0, 48):  # 48 tranches de 30min
            heure = h * 0.5
            pred = self.predire_flux(noeuds, matrice_adjacence,
                                      origine_id, destination_id, heure, jour)
            pred["heure"] = heure
            pred["heure_str"] = f"{int(heure):02d}:{int((heure%1)*60):02d}"
            resultats.append(pred)
        return resultats

    def identifier_trajets_potentiels(self, noeuds: List[NoeudMobilite],
                                       matrice_adjacence: np.ndarray,
                                       seuil_probabilite: float = 0.6) -> List[Dict]:
        """
        Identifie tous les couples OD avec forte probabilité de flux.
        Utilisé pour le matching colis-trajets.
        """
        n = len(noeuds)
        trajets_potentiels = []

        heures_cle = [7.5, 8.0, 8.5, 17.5, 18.0]  # heures de pointe

        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                for heure in heures_cle:
                    pred = self.predire_flux(noeuds, matrice_adjacence, i, j, heure, 0)
                    if pred["probabilite_flux"] >= seuil_probabilite:
                        trajets_potentiels.append({
                            "origine": noeuds[i].nom,
                            "destination": noeuds[j].nom,
                            "origine_id": i,
                            "destination_id": j,
                            "heure": heure,
                            **pred
                        })

        return sorted(trajets_potentiels,
                      key=lambda x: x["probabilite_flux"], reverse=True)
