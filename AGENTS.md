# Instructions pour les agents

- Limiter les changements au moteur de collecte et de traitement des annonces.
- Placer les connecteurs dans `src/meeopportunity_core/sources/`. Conserver l’orchestration dans `ingestion.py`, les modèles dans `models.py` et les règles de traitement dans `normalization.py` et `deduplication.py`.
- Préserver la compatibilité avec Python 3.12 et la commande `meeopportunity-core` déclarée dans `pyproject.toml`.
- Préserver la provenance des annonces et les valeurs inconnues. Utiliser des données synthétiques et des réponses simulées pour les tests.
- Garder les secrets, les données personnelles et les annonces dont la redistribution est interdite hors du dépôt.
- Vérifier les changements avec les outils disponibles et indiquer les vérifications réalisées.
