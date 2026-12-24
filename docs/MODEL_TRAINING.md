# Modèles

Ce qui prévoit, ce que cela vaut et comment le refaire. Les exigences de départ sont dans le [cahier des charges](CAHIER_DES_CHARGES.md#moteur-de-prévision).

## Ce qui est prévu

Pour chaque hôpital : patients en attente, patients présents et occupation des civières, à 1, 3 et 6 heures. Chaque prévision porte une valeur centrale (q50) et, quand elle est calibrée, un intervalle où 8 relevés sur 10 devraient tomber (q10 à q90).

## Les modèles

| Modèle | Principe | Où il en est |
| --- | --- | --- |
| `persistence-v1` | La dernière valeur connue | Affiché, sert de référence |
| `daily-naive-v2` | La valeur de la veille à la même heure | Affiché |
| `weekly-naive-v2` | La valeur de la semaine passée, même jour et même heure | Affiché |
| LightGBM | Arbres de décision, régression quantile | En ombre : scellé et vérifié, pas affiché ([guide](../ml/classical/README.md)) |
| Chronos-2 | Modèle de fondation d'Amazon, sans réglage | Comparé hors ligne ([guide](../ml/deep/README.md)) |
| TimesFM 2.5 | Modèle de fondation de Google, sans réglage | Comparé hors ligne |

**En ombre** veut dire que le modèle travaille en conditions réelles sans que ses prévisions soient montrées. Ses scores sont publiés. Il ne sera affiché que s'il fait ses preuves.

## Résultats à ce jour

Nombre de cas, sur 45 (3 hôpitaux, 3 mesures, 5 horizons), face au meilleur modèle simple. Archives d'août à décembre 2026, test sur 23 jours, du 9 novembre au 1er décembre.

| Modèle | Mieux | Égal | Moins bien |
| --- | ---: | ---: | ---: |
| LightGBM | 37 | 8 | 0 |
| TimesFM 2.5 | 34 | 10 | 1 |
| Chronos-2 | 31 | 12 | 2 |

Ces chiffres sont flatteurs : ils reposent sur des archives dont l'heure de publication est reconstituée. Rejoué sur la vraie semaine du 13 au 20 décembre, LightGBM ne bat le dernier relevé connu qu'à 6 heures, avec 10 % d'erreur en moins et des intervalles trop étroits (70 % de couverture au lieu de 80 %).

Apprendre aussi des autres urgences du Québec a été essayé le 23 décembre, à partir des mêmes archives. Le gain est trop petit pour changer de modèle : 1 % d'erreur en moins au test, moins de 1 % sur les relevés réels ([étude](../reports/backtest/toutes_urgences_20261223/README.md)).

Rapports : [modèles neuronaux](../reports/backtest/retrospectif_20261212/README.md), [LightGBM](../reports/backtest/apprentissage_classique_20261212/README.md), [rejeu](../reports/backtest/rejeu_20261220/README.md), [ablations](../reports/backtest/ablations_20261223/README.md), [alerte de dépassement](../reports/backtest/alerte_20261223/README.md).

## Règles d'apprentissage

- Découpage dans le temps, jamais au hasard : 60 % pour apprendre, 20 % pour choisir et calibrer, 20 % pour tester, avec 24 heures d'écart entre les blocs.
- La période de test ne sert ni à régler, ni à calibrer, ni à choisir.
- Tous les modèles sont comparés sur les mêmes hôpitaux, heures et échéances.
- Une variable n'est utilisée que si elle était connue au moment de prévoir. La météo réalisée après coup est interdite.
- Un trou n'est pas comblé. Sans assez d'historique, le modèle s'abstient.
- Un résultat nul ou défavorable est publié comme les autres.

## Refaire un comparatif

| Commande | Ce qu'elle fait |
| --- | --- |
| `python -m ml.evaluation.run_backtest --synthetic --models lightgbm --out DOSSIER` | Parcours complet sur des données fabriquées, comme dans la CI |
| `python -m ml.evaluation.run_backtest --archives boussole=FICHIER github=FICHIER --models lightgbm --allow-real-data --out DOSSIER` | Comparatif sur les archives réelles |
| `python -m ml.classical.train --archives ... --database --allow-real-data` | Apprend un paquet pour le service |
| `python -m ml.evaluation.replay --bundle PAQUET --start DATE --end DATE --allow-real-data --out DOSSIER` | Rejoue un paquet sur des relevés reçus après son apprentissage |
| `python -m ml.evaluation.common_model --help` | Compare un modèle appris sur toutes les urgences au modèle de service |

Les modèles neuronaux demandent un environnement séparé et 1,4 Go de poids, vérifiés par leurs empreintes. Le comparatif prend moins d'une minute par mesure sur une RTX 4060, avec 1,3 Go de mémoire graphique.

## Ce qui reste

- Réapprendre LightGBM chaque semaine : il sous-estime quand le niveau monte.
- Calibrer les intervalles de Chronos-2 et de TimesFM.
- Essayer l'adaptation LoRA de Chronos-2. Le corpus suffit (67 jours, 99 % de couverture, pour 60 jours et 80 % exigés) ; elle demande de télécharger les poids.
- Décider, au vu des [bilans](VALIDATION_PROTOCOL.md#les-bilans), si LightGBM mérite d'être affiché.
