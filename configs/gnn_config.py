from dataclasses import dataclass

@dataclass
class GNNConfig:
    excel_path: str = "data/Crowdshipping_Training_Data.xlsx"
    sheet_name: str = "Flux_GNN"
    random_seed: int = 42
    test_size: float = 0.15
    val_size: float = 0.15
    dim_embedding: int = 16
    nb_couches: int = 2
    adjacency_type: str = "knn"
    knn_k: int = 4
    save_model_path: str = "models/gnn_mobilite.pkl"
    save_metrics_path: str = "results/gnn_metrics.csv"
    sample_hours: tuple = (7.5, 8.0, 8.5, 17.5, 18.0)
    seuil_potentiel_count: int = 5
    seuil_potentiel_prob: float = 0.35
