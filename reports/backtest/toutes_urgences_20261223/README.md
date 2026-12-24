# Apprendre de toutes les urgences du Québec

**23 décembre 2026.** Le modèle de service, LightGBM, apprend chaque hôpital seul. Les archives publiques contiennent pourtant toutes les urgences du Québec. Cette étude mesure ce que les autres hôpitaux apportent aux prévisions de Chicoutimi, de Jonquière et de La Baie.

Disponibilité **reconstruite** (`availability=reconstructed`) : ces résultats sont rétrospectifs et ne valident aucune prévision scellée d'avance.

## Sommaire

1. [En bref](#1-en-bref)
2. [Les recettes comparées](#2-les-recettes-comparées)
3. [Protocole et règle](#3-protocole-et-règle)
4. [Résultats sur les archives](#4-résultats-sur-les-archives)
5. [Résultats sur les relevés reçus](#5-résultats-sur-les-relevés-reçus)
6. [Décision](#6-décision)
7. [Contrôles](#7-contrôles)
8. [Limites](#8-limites)
9. [Reproduire](#9-reproduire)

## 1. En bref

- **Le modèle de service ne change pas.** La meilleure recette ne réduit l'erreur que de 1,1 % au test et de 0,7 % sur les relevés reçus. La règle, écrite avant le calcul, demandait 2 %.
- **Un modèle appris sur toutes les urgences ne remplace pas un modèle propre à l'hôpital** : à lui seul, il se trompe un peu plus (1,2 % au test, 1,6 % sur les relevés reçus).
- **Les autres hôpitaux apportent quand même un peu.** La moyenne des deux modèles gagne surtout à 6 heures : environ 2 % d'erreur en moins au test comme sur les relevés reçus. Au test, moyenner deux modèles du même hôpital n'apporte rien (1,001) : ce petit gain vient donc des autres urgences. Sur les relevés reçus, ce témoin gagne lui aussi un peu (0,996 contre 0,993) : l'écart est trop mince pour conclure.
- Les archives citent 120 urgences. 109 ont des nombres de patients et 108 un taux d'occupation, soit environ 110 fois plus de lignes que pour un hôpital seul.

## 2. Les recettes comparées

| Recette | Ce qu'elle fait |
| --- | --- |
| Service | Le modèle actuel, appris sur le seul hôpital. C'est la référence |
| Commun | Un seul modèle appris sur toutes les urgences, puis appliqué à l'hôpital |
| Ajusté | Le modèle commun, puis des arbres qui apprennent ce qu'il rate dans l'hôpital |
| Moyenne | La moyenne des prévisions du modèle de service et du modèle commun |
| Témoin | La moyenne de deux modèles de service qui ne diffèrent que par le hasard. Il sert à lire le résultat et ne peut pas être retenu |

Pour comparer un grand hôpital et un petit, le modèle commun travaille en proportion : les niveaux et l'écart à prévoir sont divisés par la moyenne des 168 dernières heures de l'hôpital. Cette moyenne est connue au moment de prévoir. Les variables sont celles du service, plus le logarithme de cette échelle. Le modèle commun a des arbres plus fins (63 feuilles au lieu de 15) puisqu'il a plus de données. Ces réglages ont été posés avant le calcul et n'ont pas été cherchés.

Code : [`ml/classical/common.py`](../../../ml/classical/common.py).

## 3. Protocole et règle

- **Mêmes origines et même découpage** que le [comparatif du 12 décembre](../apprentissage_classique_20261212/README.md) : entraînement jusqu'au 16 octobre, validation du 17 octobre au 8 novembre, test du 9 novembre au 1er décembre. Horizons du service : 1, 3 et 6 heures, soit 27 combinaisons (3 hôpitaux, 3 mesures, 3 horizons).
- **Les autres urgences s'arrêtent aux mêmes dates.** Aucune heure de la période de test n'est montrée au modèle commun, quel que soit l'hôpital.
- **Rejeu.** Le même exercice est refait sur les relevés reçus par la plateforme : apprentissage arrêté le 13 décembre à 08 h UTC, puis prévisions sur les lots du 13 au 23 décembre avec les seules révisions connues à chaque instant.
- **Rapport** : erreur absolue moyenne de la recette divisée par celle du modèle de service, en moyenne géométrique. Sous 1, la recette se trompe moins.
- **Verdict** : « mieux » ou « moins bien » si l'intervalle à 90 % de l'écart d'erreur, par blocs de 24 heures et 2 000 tirages, exclut zéro.

**Règle écrite dans le code avant le calcul :**

1. retenir la recette dont l'erreur est la plus basse sur la seconde moitié de la validation ;
2. exiger au moins 2 % d'erreur en moins sur la validation et sur le test, avec plus de cas mieux que de cas moins bien ;
3. exiger au rejeu une erreur plus basse que le modèle de service, sans plus de cas moins bien que de cas mieux.

Le témoin a été ajouté après la première lecture des résultats. Il n'a changé ni la règle, ni les recettes, ni leurs chiffres.

## 4. Résultats sur les archives

Sur la seconde moitié de la validation, qui sert à choisir :

| Recette | Rapport en validation |
| --- | ---: |
| Commun : appris sur toutes les urgences | 1,004 |
| Ajusté : commun, puis corrigé sur l'hôpital | 0,996 |
| Moyenne du modèle de service et du commun | 0,980 |
| Témoin : moyenne de deux modèles de service | 0,996 |

Au test, fenêtres de 168 heures complètes (lecture principale) :

| Recette | Mieux | Égal | Moins bien | Rapport | 1 h | 3 h | 6 h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Commun : appris sur toutes les urgences | 1 | 24 | 2 | 1,012 | 1,003 | 1,024 | 1,010 |
| Ajusté : commun, puis corrigé sur l'hôpital | 2 | 23 | 2 | 1,002 | 0,998 | 1,013 | 0,995 |
| Moyenne du modèle de service et du commun | 8 | 18 | 1 | 0,989 | 0,995 | 0,994 | 0,978 |
| Témoin : moyenne de deux modèles de service | 3 | 23 | 1 | 1,001 | 0,999 | 1,000 | 1,004 |

Au test, toutes les origines, trous compris :

| Recette | Mieux | Égal | Moins bien | Rapport | 1 h | 3 h | 6 h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Commun : appris sur toutes les urgences | 3 | 22 | 2 | 0,976 | 0,982 | 0,983 | 0,962 |
| Ajusté : commun, puis corrigé sur l'hôpital | 3 | 22 | 2 | 0,974 | 0,985 | 0,981 | 0,957 |
| Moyenne du modèle de service et du commun | 14 | 12 | 1 | 0,968 | 0,982 | 0,968 | 0,954 |
| Témoin : moyenne de deux modèles de service | 7 | 16 | 4 | 1,001 | 0,999 | 1,001 | 1,002 |

Quand il manque des heures, les autres urgences aident un peu plus : 3,2 % d'erreur en moins pour la moyenne. Le rejeu, qui a lui aussi des trous, ne le confirme pas.

## 5. Résultats sur les relevés reçus

| Recette | Mieux | Égal | Moins bien | Rapport | 1 h | 3 h | 6 h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Commun : appris sur toutes les urgences | 4 | 15 | 8 | 1,016 | 1,020 | 1,020 | 1,007 |
| Ajusté : commun, puis corrigé sur l'hôpital | 3 | 18 | 6 | 1,015 | 1,029 | 1,022 | 0,994 |
| Moyenne du modèle de service et du commun | 4 | 19 | 4 | 0,993 | 1,005 | 0,997 | 0,978 |
| Témoin : moyenne de deux modèles de service | 3 | 23 | 1 | 0,996 | 0,997 | 0,999 | 0,993 |

Face au dernier relevé connu, sur les mêmes échéances :

| Horizon | Service / dernier relevé | Moyenne / dernier relevé | Couverture du service | Couverture de la moyenne |
| ---: | ---: | ---: | ---: | ---: |
| 1 h | 1,021 | 1,026 | 77,7 % | 77,2 % |
| 3 h | 0,956 | 0,953 | 75,8 % | 74,8 % |
| 6 h | 0,829 | 0,811 | 73,6 % | 73,4 % |

Détail de la moyenne, erreurs en patients ou en points de pourcentage :

| Mesure | Hôpital | h | n | Erreur du service | Erreur de la moyenne | Écart, intervalle à 90 % | Verdict |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| Patients en attente | Chicoutimi | 1 | 170 | 2,64 | 2,65 | +0,01 [-0,07 ; +0,07] | égal |
| Patients en attente | Chicoutimi | 3 | 158 | 5,29 | 5,44 | +0,15 [-0,10 ; +0,33] | égal |
| Patients en attente | Chicoutimi | 6 | 155 | 6,66 | 6,83 | +0,17 [-0,14 ; +0,50] | égal |
| Patients en attente | La Baie | 1 | 170 | 1,44 | 1,45 | +0,01 [-0,02 ; +0,03] | égal |
| Patients en attente | La Baie | 3 | 158 | 2,60 | 2,41 | -0,20 [-0,31 ; -0,13] | mieux |
| Patients en attente | La Baie | 6 | 155 | 3,24 | 2,81 | -0,43 [-0,73 ; -0,31] | mieux |
| Patients en attente | Jonquière | 1 | 170 | 1,52 | 1,56 | +0,04 [+0,01 ; +0,06] | moins bien |
| Patients en attente | Jonquière | 3 | 158 | 2,73 | 2,80 | +0,07 [-0,04 ; +0,21] | égal |
| Patients en attente | Jonquière | 6 | 155 | 3,88 | 3,78 | -0,10 [-0,32 ; +0,06] | égal |
| Patients présents | Chicoutimi | 1 | 170 | 3,74 | 3,77 | +0,03 [-0,10 ; +0,07] | égal |
| Patients présents | Chicoutimi | 3 | 158 | 8,29 | 8,35 | +0,07 [-0,29 ; +0,35] | égal |
| Patients présents | Chicoutimi | 6 | 155 | 10,71 | 11,01 | +0,30 [-0,58 ; +1,06] | égal |
| Patients présents | La Baie | 1 | 170 | 1,92 | 1,96 | +0,05 [+0,01 ; +0,09] | moins bien |
| Patients présents | La Baie | 3 | 158 | 3,30 | 3,33 | +0,04 [-0,06 ; +0,12] | égal |
| Patients présents | La Baie | 6 | 155 | 4,22 | 4,22 | +0,00 [-0,23 ; +0,17] | égal |
| Patients présents | Jonquière | 1 | 170 | 1,90 | 1,92 | +0,02 [-0,03 ; +0,05] | égal |
| Patients présents | Jonquière | 3 | 158 | 3,66 | 3,69 | +0,03 [-0,20 ; +0,20] | égal |
| Patients présents | Jonquière | 6 | 155 | 5,88 | 5,48 | -0,41 [-0,61 ; -0,23] | mieux |
| Occupation des civières | Chicoutimi | 1 | 228 | 4,51 | 4,48 | -0,03 [-0,13 ; +0,09] | égal |
| Occupation des civières | Chicoutimi | 3 | 226 | 8,69 | 8,53 | -0,16 [-0,43 ; +0,29] | égal |
| Occupation des civières | Chicoutimi | 6 | 223 | 11,32 | 10,94 | -0,37 [-0,95 ; +0,49] | égal |
| Occupation des civières | La Baie | 1 | 228 | 11,06 | 10,70 | -0,37 [-0,79 ; -0,06] | mieux |
| Occupation des civières | La Baie | 3 | 226 | 19,30 | 18,91 | -0,39 [-0,90 ; +0,24] | égal |
| Occupation des civières | La Baie | 6 | 223 | 23,97 | 23,68 | -0,29 [-0,99 ; +0,85] | égal |
| Occupation des civières | Jonquière | 1 | 228 | 6,14 | 6,19 | +0,04 [+0,00 ; +0,10] | moins bien |
| Occupation des civières | Jonquière | 3 | 226 | 10,67 | 10,78 | +0,11 [-0,01 ; +0,29] | égal |
| Occupation des civières | Jonquière | 6 | 223 | 13,04 | 13,53 | +0,49 [+0,18 ; +1,19] | moins bien |

## 6. Décision

**Non : pas de place en ombre pour l'instant.** La recette désignée par la validation est la moyenne.

| Condition | Exigé | Mesuré | Remplie |
| --- | --- | --- | --- |
| Rapport en validation | 0,980 au plus | 0,9801 | Non |
| Rapport au test | 0,980 au plus | 0,9887 | Non |
| Plus de cas mieux que de cas moins bien au test | Oui | 8 contre 1 | Oui |
| Rejeu : erreur plus basse, sans plus de moins bien que de mieux | Oui | 0,9933, 4 contre 4 | Oui |

La validation manque le seuil de très peu, le test nettement. Un gain de 1 % ne se verrait pas à l'écran, et il faudrait un second jeu de modèles à apprendre, à copier et à surveiller.

La question mérite d'être reposée quand les archives couvriront l'hiver, ou si un quatrième hôpital sans historique était suivi : c'est là qu'un modèle appris ailleurs serait le plus utile.

## 7. Contrôles

- **Référence retrouvée.** Le modèle de service recalculé donne exactement les erreurs publiées le 12 décembre, sur les deux lectures (écart nul). Le calcul s'arrête sinon.
- **Rejeu retrouvé.** Sur la base et les relevés dont disposait le [rejeu du 20 décembre](../rejeu_20261220/README.md), le nouveau code redonne exactement ses 27 erreurs. L'étude lit ici la copie de la plateforme en ligne, qui a deux lots de plus avant le 13 décembre et va jusqu'au 23.
- **Pas de fuite.** Remplacer par une valeur absurde toutes les heures à partir du début du test, chez tous les hôpitaux, ne change aucune prévision du début du test. La même absurdité placée dans la validation d'une autre urgence change bien le modèle commun.
- **Deux passes identiques.** L'étude entière a été calculée deux fois : mêmes chiffres pour les trois recettes.
- **Tests** : [`tests/test_common_model.py`](../../../tests/test_common_model.py), sur séries synthétiques, sans base ni réseau.

## 8. Limites

- **Pas d'hiver.** Les archives vont d'août à début décembre.
- **Une période de test déjà lue** par le comparatif du 12 décembre et par les [ablations](../ablations_20261223/README.md). Seul le rejeu apporte des jours nouveaux, et ses sept premiers jours avaient déjà servi à juger le modèle de service.
- **Dix jours de rejeu**, juste avant les fêtes, avec des heures voisines qui se ressemblent.
- **Une seule façon de mettre les hôpitaux en commun.** Un autre réglage, ou un modèle de fondation adapté à ces données, pourrait donner un autre résultat.
- Les combinaisons ne sont pas indépendantes : mêmes journées, hôpitaux voisins, mesures liées.

## 9. Reproduire

Python 3.12 et dépendances de [`ml/classical/requirements.txt`](../../../ml/classical/requirements.txt). Compter deux à quatre minutes par mesure sur le poste.

Une mesure à la fois (`patients_waiting`, `patients_present`, puis `occupancy_pct`) :

```powershell
.venv\Scripts\python.exe -m ml.evaluation.common_model run --archives boussole=CHEMIN\boussole.csv github=CHEMIN\github.csv --metric patients_waiting --reference reports\backtest\apprentissage_classique_20261212 --allow-real-data --out reports\backtest\toutes_urgences_20261223
```

```powershell
.venv\Scripts\python.exe -m ml.evaluation.common_model replay --archives boussole=CHEMIN\boussole.csv github=CHEMIN\github.csv --metric patients_waiting --copy data\local\copies_vm\20261223T0317Z --start 2026-12-13T08:00:00+00:00 --end 2026-12-23T03:00:00+00:00 --allow-real-data --out reports\backtest\toutes_urgences_20261223
```

Synthèse et décision :

```powershell
.venv\Scripts\python.exe -m ml.evaluation.common_model summary --out reports\backtest\toutes_urgences_20261223
```

Résultats complets : [archives, en attente](patients_waiting.json), [présents](patients_present.json), [occupation](occupancy_pct.json) ; [rejeu, en attente](rejeu_patients_waiting.json), [présents](rejeu_patients_present.json), [occupation](rejeu_occupancy_pct.json) ; [synthèse](synthese.json).

Données : ministère de la Santé et des Services sociaux du Québec, CC BY 4.0, par deux [archives publiques qualifiées](../../data_audit/hopitaux/qualification.md).
