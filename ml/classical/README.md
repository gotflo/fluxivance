# Modèle d'apprentissage classique

LightGBM en régression quantile directe. Il sert au comparatif G6 et tourne **en ombre** dans le service de prévision : ses prévisions sont scellées et vérifiées comme les autres, ses scores sont publiés, ses prévisions ne sont pas affichées ([ADR 0009](../../docs/decisions/0009-modeles-en-ombre.md)). Le collecteur et l'API ne le chargent pas.

## Fonctionnement

- Pour chaque série et chaque horizon, trois modèles prévoient q10, q50 et q90 de l'écart entre la valeur à l'horizon et la dernière valeur connue.
- Les variables viennent de la fenêtre de contexte (retards, moyennes, dispersion, heures manquantes) et du calendrier de Toronto. Une heure postérieure à l'origine n'est jamais lue.
- Apprentissage sur l'entraînement, arrêt anticipé sur la première moitié de la validation, calibration conforme des intervalles sur la seconde moitié, puis réapprentissage sur l'entraînement et la validation avant de prévoir le test. Le test n'est jamais lu.
- Sorties remises dans l'ordre et ramenées à zéro si elles sont négatives. Un horizon sans assez d'historique n'a aucune prévision : c'est une abstention.
- Code : [`boosting.py`](boosting.py). Tests : [`tests/test_classical.py`](../../tests/test_classical.py), [`tests/test_shadow.py`](../../tests/test_shadow.py).

## Paquet de modèles

[`train.py`](train.py) apprend sur tout l'historique disponible et écrit un paquet immuable ([`bundle.py`](bundle.py)) : un fichier par modèle et un manifeste (empreintes, versions des bibliothèques, empreinte des données, commit du code). Le nom du paquet porte la date des dernières données et l'empreinte du manifeste. Le service refuse un fichier altéré, une autre version de LightGBM, un modèle appris sur des données postérieures à l'heure de coupure ou sur des données synthétiques.

Réapprentissage chaque semaine, sur le poste, en une commande :

```powershell
.\scripts\reapprendre.ps1
```

Elle s'arrête à la première anomalie. Avec `-Essai`, elle fait tout sauf la copie. Voici ce qu'elle enchaîne :

1. Importer la branche `archive` dans la base locale ([guide](../../infra/COLLECTE_EN_LIGNE.md)).
2. Apprendre, une fois le code validé dans Git : le paquet cite le commit qui l'a produit, et la commande refuse un arbre de travail modifié (`--allow-modified-code` pour un essai). Elle relit le paquet écrit et compare ses prévisions à celles du modèle en mémoire. Vérifier `conflicts` dans sa sortie : il compte les heures où les origines réunies (archives et base) se contredisent. Les archives actuelles s'arrêtent avant les premiers relevés de la base : elles ne se recoupent qu'entre elles.
3. Copier le paquet sur la VM ([guide](../../infra/DEPLOIEMENT_GRATUIT.md#copier-un-paquet-de-modèles)).

## Installer et lancer

| Commande | Ce qu'elle fait |
| --- | --- |
| `data\tooling\uv\bin\uv.exe pip install --python .venv\Scripts\python.exe -r ml\classical\requirements.txt` | Installe LightGBM, numpy et scipy aux versions testées, sans carte graphique |
| `python -m ml.classical.train --archives boussole=FICHIER github=FICHIER --database --allow-real-data` | Apprend sur les archives et la base, écrit le paquet dans `data/models/lightgbm` |
| `python -m ml.classical.train --synthetic --out DOSSIER` | Même parcours sur la série synthétique étiquetée, comme dans la CI |
| `python -m ml.evaluation.replay --bundle PAQUET --start DATE --end DATE --allow-real-data --out DOSSIER` | Rejoue un paquet sur des relevés reçus après son apprentissage |
| `python -m ml.evaluation.run_backtest --synthetic --models lightgbm --out DOSSIER` | Essai sur la série synthétique étiquetée, comme dans la CI |
| `python -m ml.evaluation.run_backtest --archives ... --models lightgbm --allow-real-data --out DOSSIER` | Comparatif sur les archives réelles ; `--complete-windows` pour les couples du comparatif neuronal |

En service, limiter le calcul à un fil (`OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`) : plusieurs fils ralentissent une prévision isolée et réservent de la mémoire inutilement sur un petit serveur.

## Résultats

Comparatif du 12 décembre 2026 : [rapport](../../reports/backtest/apprentissage_classique_20261212/README.md). Sur les mêmes couples que Chronos-2 et TimesFM 2.5, LightGBM fait mieux que le meilleur modèle simple dans 37 combinaisons sur 45, jeu égal dans 8, moins bien dans aucune. Il sous-estime quand le niveau monte : il doit être réappris chaque semaine.

Apprentissage sur toutes les urgences des archives, 23 décembre 2026 : [étude](../../reports/backtest/toutes_urgences_20261223/README.md), code dans [`common.py`](common.py). Non retenu : le gain reste sous le seuil fixé d'avance.

Rejeu du 13 au 20 décembre 2026 : [rapport](../../reports/backtest/rejeu_20261220/README.md). Sur cette semaine de relevés réels, il ne fait pas mieux que le dernier relevé connu à 1 et 3 heures, et réduit l'erreur de 10 % à 6 heures (6 % contre le meilleur modèle simple). Ses intervalles à 6 heures sont trop étroits (70 % de couverture au lieu de 80 %).
