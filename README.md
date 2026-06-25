# Crowdshipping - Logistic Optimization

Ce projet académique vise à transformer un prototype de prédiction de flux domicile-travail et de matching colis-trajecteurs en une architecture modulaire et exécutable.

## Structure du projet
- `ai_modules/`: modules IA et GNN
- `algorithms/`: algorithmes d'optimisation et de routage
- `data/`: chargement, génération et description des données
- `training/`: scripts d'entraînement et d'expérimentation
- `configs/`: configurations et paramètres de référence
- `models/`: sauvegarde des modèles entraînés
- `results/`: métriques et résultats d'expériences
- `tests/`: tests unitaires
- `platform/`: moteur de matching et simulation
- `utils/`: utilitaires partagés

## Exécution principale
```bash
python training/train_gnn.py
```

## Objectif
- charger les données Excel `data/Crowdshipping_Training_Data.xlsx`
- entraîner un modèle GNN supervisé pour prédire `nb_usagers`
- évaluer les performances sur train / validation / test
- sauvegarder le modèle et les métriques
