import os
import sys
import csv

import joblib

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from ai_modules.gnn_mobilite import GNNMobilite
from data.data_loader import (
    load_flux_dataframe,
    build_nodes_from_default,
    build_nodes_from_dataframe,
    build_adjacency,
    split_train_val_test,
)
from configs.gnn_config import GNNConfig


def build_nodes(df):
    nodes = build_nodes_from_dataframe(df)
    if nodes is not None and len(nodes) > 0:
        return nodes
    return build_nodes_from_default()


def save_model(model: GNNMobilite, path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    joblib.dump(model, path)


def save_metrics(metrics: dict, path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, mode='w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(['metric', 'value'])
        for key, value in metrics.items():
            writer.writerow([key, value])


def run_training(config: GNNConfig) -> None:
    print('=== Pipeline d\'entraînement GNN ===')
    df = load_flux_dataframe(config.excel_path, config.sheet_name)
    print(f'Chargé {len(df)} lignes depuis {config.sheet_name}')

    nodes = build_nodes(df)
    print(f'Utilisation de {len(nodes)} noeuds de mobilité')

    adjacency = build_adjacency(
        nodes,
        adjacency_type=config.adjacency_type,
        knn_k=config.knn_k,
    )
    print('Matrice d\'adjacence construite')

    train_df, val_df, test_df = split_train_val_test(
        df,
        test_size=config.test_size,
        val_size=config.val_size,
        random_seed=config.random_seed,
    )
    print(f'Split train/val/test : {len(train_df)}/{len(val_df)}/{len(test_df)}')

    gnn = GNNMobilite(
        dim_embedding=config.dim_embedding,
        nb_couches=config.nb_couches,
        learning_rate=0.01,
        epochs=150,
        batch_size=32,
        use_log_target=True,
        random_seed=config.random_seed,
    )

    X_train, y_train = gnn.prepare_dataset(train_df, nodes, adjacency)
    X_val, y_val = gnn.prepare_dataset(val_df, nodes, adjacency)
    X_test, y_test = gnn.prepare_dataset(test_df, nodes, adjacency)

    print('Début de l\'entraînement...')
    metrics_train = gnn.fit(X_train, y_train, X_val=X_val, y_val=y_val)
    print('Évaluation sur le jeu de test...')
    metrics_test = gnn.evaluate(X_test, y_test)
    metrics = {**metrics_train, **{'test_' + k: v for k, v in metrics_test.items()}}

    print('=== Résultats d\'évaluation ===')
    for k, v in metrics.items():
        print(f'{k}: {v:.4f}')

    save_model(gnn, config.save_model_path)
    save_metrics(metrics, config.save_metrics_path)
    print(f'Modèle sauvegardé dans {config.save_model_path}')
    print(f'Métriques sauvegardées dans {config.save_metrics_path}')


if __name__ == '__main__':
    cfg = GNNConfig()
    run_training(cfg)
