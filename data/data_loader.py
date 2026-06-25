import os
from typing import Dict, List, Tuple, Optional

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from ai_modules.gnn_mobilite import NoeudMobilite
from data.zones_mobilite import ZONES_DATA

COLUMN_ALIASES = {
    "origine_id": ["origine_id", "origin_id", "source_id", "from_id"],
    "destination_id": ["destination_id", "dest_id", "destination", "to_id"],
    "heure": ["heure", "time", "horaire"],
    "jour_semaine": ["jour_semaine", "day_of_week", "weekday", "jour"],
    "nb_usagers": ["nb_usagers", "usagers", "flux", "count", "passagers"],
    "mode_transport": ["mode_transport", "transport_mode", "mode"],
}


def load_flux_dataframe(path_excel: str, sheet_name: str = "Flux_GNN") -> pd.DataFrame:
    if not os.path.exists(path_excel):
        df = _generate_default_flux_dataframe()
        df.to_excel(path_excel, sheet_name=sheet_name, index=False, engine="openpyxl")
        return df

    try:
        df = pd.read_excel(path_excel, sheet_name=sheet_name, engine="openpyxl")
    except Exception:
        df = _generate_default_flux_dataframe()
        df.to_excel(path_excel, sheet_name=sheet_name, index=False, engine="openpyxl")
        return df

    try:
        df = standardize_flux_columns(df)
    except ValueError:
        df = _generate_default_flux_dataframe()
        df.to_excel(path_excel, sheet_name=sheet_name, index=False, engine="openpyxl")
    return df


def _generate_default_flux_dataframe() -> pd.DataFrame:
    rows = []
    modes = ["voiture", "velo", "transport_commun"]
    hours = [7.5, 8.0, 17.5, 18.0]
    n = len(ZONES_DATA)

    for o in range(n):
        for d in range(n):
            if o == d:
                continue
            for h in hours:
                for day in range(5):
                    rows.append({
                        "origine_id": o,
                        "destination_id": d,
                        "heure": h,
                        "jour_semaine": day,
                        "nb_usagers": max(1, ((o + d + day) * 5 + int(h * 10)) % 50 + 1),
                        "mode_transport": modes[(o + d + day) % len(modes)],
                    })

    return pd.DataFrame(rows)


def standardize_flux_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    lower_columns = {col.lower(): col for col in df.columns}
    rename_map = {}

    for target, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias.lower() in lower_columns:
                rename_map[lower_columns[alias.lower()]] = target
                break

    df = df.rename(columns=rename_map)
    required = ["origine_id", "destination_id", "heure", "jour_semaine", "nb_usagers"]
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(
            "La feuille Flux_GNN doit contenir au moins les colonnes : "
            f"{', '.join(required)}. Colonnes manquantes : {', '.join(missing)}"
        )

    return df


def build_nodes_from_default() -> List[NoeudMobilite]:
    from data.zones_mobilite import ZONES_DATA

    return [
        NoeudMobilite(
            id=i,
            nom=zone["nom"],
            lat=float(zone["lat"]),
            lon=float(zone["lon"]),
            type_zone=zone.get("type", "mixte"),
            densite_population=int(zone.get("pop", 0)),
            nb_emplois=int(zone.get("emplois", 0)),
        )
        for i, zone in enumerate(ZONES_DATA)
    ]


def build_nodes_from_dataframe(df: pd.DataFrame) -> Optional[List[NoeudMobilite]]:
    columns = set(df.columns.str.lower())
    required = {"zone_id", "zone_nom", "lat", "lon", "type_zone", "densite_population", "nb_emplois"}
    if not required.issubset(columns):
        return None

    nodes = []
    unique_zones = df.drop_duplicates(
        subset=["zone_id", "zone_nom", "lat", "lon", "type_zone", "densite_population", "nb_emplois"]
    )
    for idx, row in unique_zones.iterrows():
        nodes.append(
            NoeudMobilite(
                id=int(row["zone_id"]),
                nom=str(row["zone_nom"]),
                lat=float(row["lat"]),
                lon=float(row["lon"]),
                type_zone=str(row["type_zone"]),
                densite_population=int(row["densite_population"]),
                nb_emplois=int(row["nb_emplois"]),
            )
        )
    return sorted(nodes, key=lambda node: node.id)


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlambda = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(dlambda / 2) ** 2
    return 2 * 6371.0 * np.arcsin(np.sqrt(a))


def build_adjacency(
    nodes: List[NoeudMobilite],
    adjacency_type: str = "knn",
    knn_k: int = 4,
    distance_threshold_km: float = 15.0,
) -> np.ndarray:
    n = len(nodes)
    adjacency = np.zeros((n, n), dtype=np.float32)
    coordinates = np.array([[node.lat, node.lon] for node in nodes], dtype=float)

    if adjacency_type == "complete":
        adjacency[:] = 1.0
        np.fill_diagonal(adjacency, 0.0)
        return adjacency

    distances = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(n):
            if i == j:
                distances[i, j] = 0.0
            else:
                distances[i, j] = haversine(
                    coordinates[i, 0], coordinates[i, 1], coordinates[j, 0], coordinates[j, 1]
                )

    if adjacency_type == "knn":
        for i in range(n):
            neighbors = np.argsort(distances[i])[1 : knn_k + 1]
            adjacency[i, neighbors] = 1.0
    elif adjacency_type == "threshold":
        adjacency[distances <= distance_threshold_km] = 1.0
        np.fill_diagonal(adjacency, 0.0)
    else:
        raise ValueError(f"Type d'adjacence inconnu : {adjacency_type}")

    return adjacency


def split_train_val_test(
    df: pd.DataFrame,
    test_size: float = 0.15,
    val_size: float = 0.15,
    random_seed: int = 42,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if val_size + test_size >= 1.0:
        raise ValueError("La somme test_size + val_size doit être inférieure à 1.0")

    remaining = 1.0 - test_size
    train_size = remaining - val_size
    train, test = train_test_split(
        df,
        test_size=test_size,
        random_state=random_seed,
        shuffle=True,
    )
    train, val = train_test_split(
        train,
        test_size=val_size / remaining,
        random_state=random_seed,
        shuffle=True,
    )
    return train.reset_index(drop=True), val.reset_index(drop=True), test.reset_index(drop=True)
