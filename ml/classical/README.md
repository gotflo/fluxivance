# Modèle d'apprentissage classique

LightGBM en régression quantile directe, pour le comparatif G6. Comme les challengers neuronaux, il reste hors ligne : le collecteur ne le charge pas, il ne lit aucune base et n'inscrit aucune prévision.

## Fonctionnement

- Pour chaque série et chaque horizon, trois modèles prévoient q10, q50 et q90 de l'écart entre la valeur à l'horizon et la dernière valeur connue.
- Les variables viennent de la fenêtre de contexte (retards, moyennes, dispersion, heures manquantes) et du calendrier de Toronto. Une heure postérieure à l'origine n'est jamais lue.
- Apprentissage sur l'entraînement, arrêt anticipé sur la première moitié de la validation, calibration conforme des intervalles sur la seconde moitié, puis réapprentissage sur l'entraînement et la validation avant de prévoir le test. Le test n'est jamais lu.
- Sorties remises dans l'ordre et ramenées à zéro si elles sont négatives. Un horizon sans assez d'historique n'a aucune prévision : c'est une abstention.
- Code : [`boosting.py`](boosting.py). Tests : [`tests/test_classical.py`](../../tests/test_classical.py).

## Installer et lancer

| Commande | Ce qu'elle fait |
| --- | --- |
| `data\tooling\uv\bin\uv.exe pip install --python .venv\Scripts\python.exe -r ml\classical\requirements.txt` | Installe LightGBM, numpy et scipy aux versions testées, sans carte graphique |
| `python -m ml.evaluation.run_backtest --synthetic --models lightgbm --out DOSSIER` | Essai sur la série synthétique étiquetée, comme dans la CI |
| `python -m ml.evaluation.run_backtest --archives ... --models lightgbm --allow-real-data --out DOSSIER` | Comparatif sur les archives réelles ; `--complete-windows` pour les couples du comparatif neuronal |

En service, limiter le calcul à un fil (`OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`) : plusieurs fils ralentissent une prévision isolée et réservent de la mémoire inutilement sur un petit serveur.

## Résultats

Comparatif du 12 décembre 2026 : [rapport](../../reports/backtest/apprentissage_classique_20261212/README.md). Sur les mêmes couples que Chronos-2 et TimesFM 2.5, LightGBM fait mieux que le meilleur modèle simple dans 37 combinaisons sur 45, jeu égal dans 8, moins bien dans aucune. Il sous-estime quand le niveau monte : en service, il devra être réappris chaque semaine.
