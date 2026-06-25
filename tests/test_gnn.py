import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ai_modules.gnn_mobilite import GNNMobilite, NoeudMobilite
from data.data_loader import build_adjacency


def test_gnn_prepare_dataset():
    noeuds = [
        NoeudMobilite(0, "A", 0.0, 0.0, "residentiel", 10000, 5000),
        NoeudMobilite(1, "B", 0.1, 0.1, "commercial", 20000, 15000),
    ]
    adj = build_adjacency(noeuds, adjacency_type="complete")
    df = pd.DataFrame([
        {"origine_id": 0, "destination_id": 1, "heure": 8.0, "jour_semaine": 0, "nb_usagers": 25},
        {"origine_id": 1, "destination_id": 0, "heure": 17.5, "jour_semaine": 0, "nb_usagers": 12},
    ])

    gnn = GNNMobilite(dim_embedding=8, nb_couches=1, epochs=1, batch_size=2)
    X, y = gnn.prepare_dataset(df, noeuds, adj)

    assert X.shape == (2, gnn.dim_embedding * 2 + 3 + 3)
    assert y.shape == (2, 1)
    assert np.all(y >= 0)


def test_gnn_fit_and_predict():
    noeuds = [
        NoeudMobilite(0, "A", 0.0, 0.0, "residentiel", 10000, 5000),
        NoeudMobilite(1, "B", 0.1, 0.1, "commercial", 20000, 15000),
    ]
    adj = build_adjacency(noeuds, adjacency_type="complete")
    df = pd.DataFrame([
        {"origine_id": 0, "destination_id": 1, "heure": 8.0, "jour_semaine": 0, "nb_usagers": 25},
        {"origine_id": 1, "destination_id": 0, "heure": 17.5, "jour_semaine": 0, "nb_usagers": 12},
    ])

    gnn = GNNMobilite(dim_embedding=8, nb_couches=1, epochs=2, batch_size=1)
    X, y = gnn.prepare_dataset(df, noeuds, adj)
    gnn.fit(X, y)
    pred = gnn.predict(X)

    assert pred.shape == (2,)
    assert np.all(pred >= 0)


def test_predire_flux_returns_dict():
    noeuds = [
        NoeudMobilite(0, "A", 0.0, 0.0, "residentiel", 10000, 5000),
        NoeudMobilite(1, "B", 0.1, 0.1, "commercial", 20000, 15000),
    ]
    adj = build_adjacency(noeuds, adjacency_type="complete")
    gnn = GNNMobilite(dim_embedding=8, nb_couches=1, epochs=1, batch_size=1)
    gnn.trained = True

    result = gnn.predict_flux(noeuds, adj, 0, 1, 8.0, 0)
    assert isinstance(result, dict)
    assert "nb_usagers_estime" in result
    assert "probabilite_flux" in result
    assert "heure_pic" in result
    assert "confidence" in result
