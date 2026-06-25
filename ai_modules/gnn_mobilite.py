"""
Crowdshipping - Module GNN : prédiction supervisée des flux de mobilité.

Ce module est structuré pour un pipeline d'entraînement à partir de données
Excel réelles. Il sépare clairement :
- prétraitement et encodage des noeuds,
- message passing GNN,
- couche de prédiction supervisée,
- évaluation et génération de trajets potentiels.
"""

import math
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple

import numpy as np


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
    mode_transport: Optional[str] = None


class GNNMobilite:
    """
    Prototype de GNN pour prédiction des flux.

    Ce composant gère :
    - le prétraitement des données d'entrées,
    - l'agrégation GraphSAGE sur un graphe de zones,
    - une couche de prédiction supervisée.
    """

    def __init__(
        self,
        dim_embedding: int = 16,
        nb_couches: int = 2,
        learning_rate: float = 1e-2,
        epochs: int = 200,
        batch_size: int = 64,
        use_log_target: bool = True,
        random_seed: int = 42,
    ):
        self.dim_embedding = dim_embedding
        self.nb_couches = nb_couches
        self.learning_rate = learning_rate
        self.epochs = epochs
        self.batch_size = batch_size
        self.use_log_target = use_log_target
        self.random_seed = random_seed
        self.trained = False
        self.poids_couches = []
        self.W_pred = None
        self.b_pred = None
        self._init_weights()

    def _init_weights(self):
        np.random.seed(self.random_seed)
        node_input_dim = 6  # type_zone OHE 4 + log_densite + log_emplois
        self.poids_couches = []

        for couche_idx in range(self.nb_couches):
            dim_in = node_input_dim if couche_idx == 0 else self.dim_embedding
            W_self = np.random.randn(dim_in, self.dim_embedding) * np.sqrt(2.0 / max(dim_in, 1))
            W_neigh = np.random.randn(dim_in, self.dim_embedding) * np.sqrt(2.0 / max(dim_in, 1))
            self.poids_couches.append({"W_self": W_self, "W_neigh": W_neigh})

        feature_dim = self.dim_embedding * 2 + 6
        self.W_pred = np.random.randn(feature_dim, 1).astype(np.float32) * 0.1
        self.b_pred = np.zeros((1,), dtype=np.float32)

    def _encode_zone(self, noeud: NoeudMobilite) -> np.ndarray:
        types = {
            "residentiel": [1, 0, 0, 0],
            "commercial": [0, 1, 0, 0],
            "industriel": [0, 0, 1, 0],
            "mixte": [0, 0, 0, 1],
        }
        ohe = types.get(noeud.type_zone.lower(), [0, 0, 0, 1])
        log_densite = math.log1p(noeud.densite_population) / 10.0
        log_emplois = math.log1p(noeud.nb_emplois) / 10.0
        return np.array(ohe + [log_densite, log_emplois], dtype=np.float32)

    def _encode_temporal(self, heure: float, jour: int) -> np.ndarray:
        sin_heure = math.sin(2 * math.pi * heure / 24.0)
        cos_heure = math.cos(2 * math.pi * heure / 24.0)
        facteur_jour = 1.0 if 0 <= jour < 5 else 0.3
        return np.array([sin_heure, cos_heure, facteur_jour], dtype=np.float32)

    def _relu(self, x: np.ndarray) -> np.ndarray:
        return np.maximum(0.0, x)

    def _message_passing(self, noeuds: List[NoeudMobilite], matrice_adjacence: np.ndarray) -> np.ndarray:
        H = np.vstack([self._encode_zone(noeud) for noeud in noeuds]).astype(np.float32)

        for couche_idx in range(self.nb_couches):
            W_self = self.poids_couches[couche_idx]["W_self"]
            W_neigh = self.poids_couches[couche_idx]["W_neigh"]
            H_new = np.zeros((len(noeuds), self.dim_embedding), dtype=np.float32)

            for i in range(len(noeuds)):
                h_self = H[i] @ W_self
                voisins = np.where(matrice_adjacence[i] > 0)[0]
                if len(voisins) > 0:
                    h_voisins = H[voisins].mean(axis=0) @ W_neigh
                else:
                    h_voisins = np.zeros(self.dim_embedding, dtype=np.float32)
                H_new[i] = self._relu(h_self + h_voisins)

            norms = np.linalg.norm(H_new, axis=1, keepdims=True) + 1e-8
            H = H_new / norms

        return H

    def _format_mode(self, mode_transport: Optional[str]) -> np.ndarray:
        modes = ["voiture", "velo", "transport_commun"]
        onehot = np.zeros((len(modes),), dtype=np.float32)
        if isinstance(mode_transport, str):
            key = mode_transport.lower().strip().replace(" ", "_")
            if key in modes:
                onehot[modes.index(key)] = 1.0
        return onehot

    def prepare_dataset(
        self,
        df,
        noeuds: List[NoeudMobilite],
        matrice_adjacence: np.ndarray,
        target_column: str = "nb_usagers",
    ) -> Tuple[np.ndarray, np.ndarray]:
        if df.empty:
            raise ValueError("Le DataFrame d'entraînement est vide")

        H = self._message_passing(noeuds, matrice_adjacence)
        features = []
        labels = []

        for _, row in df.iterrows():
            origine_id = int(row["origine_id"])
            destination_id = int(row["destination_id"])
            if origine_id >= len(noeuds) or destination_id >= len(noeuds):
                raise IndexError("origine_id ou destination_id dépasse le nombre de noeuds")

            h_od = np.concatenate([H[origine_id], H[destination_id]])
            h_temps = self._encode_temporal(float(row["heure"]), int(row["jour_semaine"]))
            h_mode = self._format_mode(row.get("mode_transport") if hasattr(row, "get") else None)
            x = np.concatenate([h_od, h_temps, h_mode]).astype(np.float32)
            y = float(row[target_column])
            if self.use_log_target:
                y = math.log1p(max(y, 0.0))
            features.append(x)
            labels.append(y)

        X = np.stack(features, axis=0)
        y = np.asarray(labels, dtype=np.float32).reshape(-1, 1)
        return X, y

    def _denormalize_target(self, y_pred: np.ndarray) -> np.ndarray:
        if self.use_log_target:
            return np.expm1(y_pred).astype(np.float32)
        return y_pred.astype(np.float32)

    def fit(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_val: Optional[np.ndarray] = None,
        y_val: Optional[np.ndarray] = None,
    ) -> Dict[str, float]:
        if X_train.ndim != 2 or y_train.ndim != 2:
            raise ValueError("X_train et y_train doivent être des tableaux 2D")

        n_samples = X_train.shape[0]
        n_batches = max(1, n_samples // self.batch_size)
        self.trained = False

        progress_interval = max(1, self.epochs // 30)

        for epoch in range(1, self.epochs + 1):
            indices = np.arange(n_samples)
            np.random.shuffle(indices)
            epoch_loss = 0.0

            for batch_idx in range(n_batches):
                batch_indices = indices[batch_idx * self.batch_size : (batch_idx + 1) * self.batch_size]
                X_batch = X_train[batch_indices]
                y_batch = y_train[batch_indices]
                preds = X_batch @ self.W_pred + self.b_pred
                error = preds - y_batch
                loss = float(np.mean(error ** 2))
                epoch_loss += loss
                grad_w = (2.0 / len(batch_indices)) * (X_batch.T @ error)
                grad_b = (2.0 / len(batch_indices)) * np.sum(error, axis=0)
                self.W_pred -= self.learning_rate * grad_w
                self.b_pred -= self.learning_rate * grad_b

            epoch_loss /= n_batches
            if epoch == 1 or epoch == self.epochs or epoch % progress_interval == 0:
                message = f"Epoch {epoch}/{self.epochs} - train_mse={epoch_loss:.4f}"
                if X_val is not None and y_val is not None:
                    val_preds = X_val @ self.W_pred + self.b_pred
                    val_loss = float(np.mean((val_preds - y_val) ** 2))
                    message += f" - val_mse={val_loss:.4f}"
                print(message)

        self.trained = True
        metrics = {"train_mse": epoch_loss}
        if X_val is not None and y_val is not None:
            val_preds = X_val @ self.W_pred + self.b_pred
            metrics["val_mse"] = float(np.mean((val_preds - y_val) ** 2))
        return metrics

    def predict(self, X: np.ndarray) -> np.ndarray:
        if X.ndim == 1:
            X = X.reshape(1, -1)
        preds = X @ self.W_pred + self.b_pred
        return self._denormalize_target(preds).reshape(-1)

    def evaluate(self, X: np.ndarray, y_true: np.ndarray) -> Dict[str, float]:
        from utils.metrics import regression_metrics

        y_pred = self.predict(X)
        if self.use_log_target and y_true.ndim == 2:
            y_true = self._denormalize_target(y_true).reshape(-1)
        return regression_metrics(y_true.reshape(-1), y_pred.reshape(-1))

    def predict_flux(
        self,
        noeuds: List[NoeudMobilite],
        matrice_adjacence: np.ndarray,
        origine_id: int,
        destination_id: int,
        heure: float,
        jour_semaine: int,
        mode_transport: Optional[str] = None,
    ) -> Dict[str, float]:
        H = self._message_passing(noeuds, matrice_adjacence)
        h_od = np.concatenate([H[origine_id], H[destination_id]])
        h_temps = self._encode_temporal(heure, jour_semaine)
        h_mode = self._format_mode(mode_transport)
        x = np.concatenate([h_od, h_temps, h_mode]).astype(np.float32)
        nb_usagers_estime = float(self.predict(x.reshape(1, -1))[0])
        probabilite = 1.0 / (1.0 + math.exp(-max(-10.0, min(10.0, (nb_usagers_estime - 10) / 10))))

        return {
            "nb_usagers_estime": round(max(0.0, nb_usagers_estime), 2),
            "probabilite_flux": round(probabilite, 3),
            "heure_pic": self._detecter_heure_pic(heure, jour_semaine),
            "confidence": 0.3 + min(0.65, probabilite),
        }

    def identifier_trajets_potentiels(
        self,
        noeuds: List[NoeudMobilite],
        matrice_adjacence: np.ndarray,
        seuil_probabilite: float = 0.6,
        heures_cle: Optional[List[float]] = None,
    ) -> List[Dict[str, float]]:
        if not self.trained:
            raise RuntimeError("Le modèle doit être entraîné avant d'identifier des trajets potentiels")
        if heures_cle is None:
            heures_cle = [7.5, 8.0, 8.5, 17.5, 18.0]

        n = len(noeuds)
        candidats = []
        for origine_id in range(n):
            for destination_id in range(n):
                if origine_id == destination_id:
                    continue
                for heure in heures_cle:
                    prediction = self.predict_flux(
                        noeuds,
                        matrice_adjacence,
                        origine_id,
                        destination_id,
                        heure,
                        0,
                    )
                    if prediction["probabilite_flux"] >= seuil_probabilite:
                        candidats.append({
                            "origine_id": origine_id,
                            "destination_id": destination_id,
                            "heure": heure,
                            **prediction,
                        })
        return sorted(candidats, key=lambda item: item["probabilite_flux"], reverse=True)
