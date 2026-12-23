# Alerte expérimentale de dépassement (F21) : évaluation et décision

**23 décembre 2026.** Disponibilité **reconstruite** : ces résultats portent sur des archives historiques. Ils peuvent écarter l'alerte ou la rendre candidate, jamais l'activer.

L'alerte étudiée donne la probabilité que l'occupation des civières d'une urgence dépasse 100 % dans 1, 3 ou 6 heures. Elle décrit une occupation agrégée. Elle ne sert ni au triage, ni à un conseil de soins, ni au choix d'un hôpital.

## Sommaire

1. [Décision](#1-décision)
2. [Règle de décision](#2-règle-de-décision)
3. [Protocole](#3-protocole)
4. [Résultat par hôpital et par horizon](#4-résultat-par-hôpital-et-par-horizon)
5. [Score de Brier et aire précision-rappel](#5-score-de-brier-et-aire-précision-rappel)
6. [Faux positifs et rappel](#6-faux-positifs-et-rappel)
7. [Fiabilité](#7-fiabilité)
8. [Limites](#8-limites)
9. [Ce qu'il faudrait pour l'activer](#9-ce-quil-faudrait-pour-lactiver)
10. [Reproduire](#10-reproduire)

## 1. Décision

- **L'alerte reste désactivée partout.**
- Sur neuf combinaisons (3 hôpitaux, 3 horizons), une seule remplit la règle : Jonquière à 1 heure. Elle devient candidate, sans plus.
- Cette candidate n'annonce rien d'avance. Au seuil choisi, elle signale 0 des 23 dépassements qui n'étaient pas encore en cours à l'origine : elle confirme surtout un dépassement déjà visible. Ce constat ne fait pas partie de la règle, mais il suffit pour ne pas recommander l'activation.
- Jonquière à 3 et 6 heures : le Brier est meilleur que celui de la meilleure méthode simple, mais les probabilités ne sont pas assez fiables. À 3 heures, l'écart est de 0,0606 pour une limite de 0,06. La limite a été fixée avant : elle n'est pas arrondie après coup.
- Chicoutimi : 34 ou 35 heures de dépassement, sur 5 journées. C'est trop peu pour conclure, dans un sens ou dans l'autre.
- La Baie : LightGBM fait moins bien que la persistance calibrée à 1 heure et à 6 heures, et ne fait pas mieux à 3 heures. Il y annonce au moins 1,5 fois trop de dépassements. À 1 heure, plus de la moitié de cet excès vient des heures où le dernier relevé est de 100 % juste (section 8).

## 2. Règle de décision

Écrite dans [`ml/evaluation/alert.py`](../../../ml/evaluation/alert.py) et dans ce rapport avant la lecture du test, puis recopiée dans [choix.json](choix.json) avec l'heure. Elle n'a pas changé depuis.

L'alerte n'est candidate, pour un hôpital et un horizon, que si les quatre conditions sont réunies :

| Condition | Limite | Pourquoi |
| --- | --- | --- |
| Gain sur la meilleure méthode simple | Intervalle à 90 % de la différence de Brier entièrement sous zéro (blocs de 24 heures, 2 000 tirages) | Même règle que les comparatifs précédents. La méthode simple est choisie sur la validation |
| Effectif | Au moins 100 heures avec dépassement et 100 heures sans, chacune sur au moins 10 journées | Avec 100 cas indépendants, un rappel ou un taux de fausses alertes est connu à 5 points près (erreur type). Des heures voisines se ressemblent : il faut donc aussi des journées distinctes |
| Fiabilité | Écart moyen d'au plus 0,06 entre probabilité annoncée et fréquence observée, et total annoncé entre 0,75 et 1,33 fois le total observé | Limites réglées sur des séries simulées, pas sur les archives |
| Seuil | Un seuil d'alerte utilisable existe sur la validation | Sans dépassement signalé sur la validation, aucun seuil n'est défendable |

Même candidate, l'alerte resterait désactivée : son activation serait à prouver sur des prévisions réelles.

Les limites de fiabilité viennent d'une simulation : avec une probabilité parfaitement calibrée et des heures qui se ressemblent au moins autant que les vraies, la condition est remplie dans 86 à 100 % des tirages à 1 et 3 heures, mais dans 60 à 73 % seulement à 6 heures. À 6 heures, un refus pour ce seul motif peut donc venir du hasard. La règle préfère cette erreur à une alerte trompeuse.

## 3. Protocole

- **Données** : les deux archives qualifiées le 3 décembre (Boussole et miroir GitHub), réunies heure par heure. Les empreintes sont dans [choix.json](choix.json).
- **Dépassement** : taux strictement supérieur à 100 %. Un taux de 100 % juste n'en est pas un, aucun taux n'est plafonné, et une valeur absente à l'origine ou à l'échéance retire le couple.
- **Découpage** : celui du [comparatif du 12 décembre](../apprentissage_classique_20261212/README.md#3-protocole), avec la même purge de 24 heures. Origines d'entraînement jusqu'au 16 octobre, de validation du 17 octobre au 8 novembre, de test du 9 novembre au 1er décembre.
- **Deux étapes séparées** : `choose` reçoit des séries coupées au début du test et fige tous les choix ; `judge` lit ensuite le test, et refuse de continuer si la règle ou les archives ont changé.

Méthodes comparées, sur les mêmes couples :

| Méthode | Probabilité donnée |
| --- | --- |
| Fréquence historique | Part des dépassements à la même heure de la journée, à l'heure de Toronto (au moins 30 cas par heure) |
| Persistance | 1 si le dépassement est en cours, 0 sinon |
| Persistance calibrée | Part des dépassements observée après une heure en dépassement, ou après une heure sans |
| LightGBM | Tirée des quantiles q10, q50 et q90, calculés comme ceux du modèle en ombre |

- La persistance calibrée s'ajoute aux deux méthodes simples prévues au départ. Une probabilité de 0 ou de 1 est très pénalisée par le score de Brier : sans cette version, LightGBM aurait eu un adversaire trop faible.
- **Approche LightGBM** : les quantiles l'emportent sur un classifieur binaire aux mêmes variables, avec un Brier moyen de 0,0669 contre 0,0738 sur la seconde moitié de la validation. Sans la marge de calibration, apprise sur cette même moitié, le résultat est le même (0,0665). Cet avantage vient de Chicoutimi : le classifieur était meilleur dans les six autres combinaisons. Il n'a pas été essayé sur le test, pour ne pas choisir après coup.
- **Quantiles et probabilité** : une demi-loi normale de chaque côté de la médiane, qui passe par q10, q50 et q90.
- **Seuil d'alerte** : le meilleur F1 sur la seconde moitié de la validation, par pas de 0,05. F1 donne le même poids à une fausse alerte et à un dépassement manqué ; aucun autre arbitrage n'a été fixé pour le projet.
- **Avant le test**, toutes les méthodes sont réapprises sur l'entraînement et la validation réunis.

Part des heures en dépassement, à l'horizon de 1 heure :

| Hôpital | Entraînement | Validation | Test |
| --- | ---: | ---: | ---: |
| Chicoutimi | 46 sur 1 588 (2,9 %) | 44 sur 499 (8,8 %) | 34 sur 485 (7,0 %) |
| Jonquière | 113 sur 1 596 (7,1 %) | 37 sur 507 (7,3 %) | 162 sur 488 (33,2 %) |
| La Baie | 116 sur 1 594 (7,3 %) | 45 sur 507 (8,9 %) | 52 sur 490 (10,6 %) |

## 4. Résultat par hôpital et par horizon

Écart de Brier : LightGBM moins la méthode simple choisie sur la validation. Négatif : LightGBM fait mieux. Entre parenthèses, le nombre de journées avec au moins un dépassement.

| Hôpital | Horizon | Couples | Dépassements (journées) | Écart de Brier | Intervalle à 90 % | Écart de fiabilité | Annoncé / observé | Décision |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | --- |
| Chicoutimi | 1 h | 485 | 34 (5) | -0,004 | [-0,014 ; +0,004] | 0,023 | 1,22 | refusée : gain non démontré, effectif insuffisant |
| Chicoutimi | 3 h | 475 | 34 (5) | -0,013 | [-0,039 ; +0,004] | 0,017 | 1,14 | refusée : gain non démontré, effectif insuffisant |
| Chicoutimi | 6 h | 463 | 35 (5) | -0,022 | [-0,062 ; +0,003] | 0,019 | 1,01 | refusée : gain non démontré, effectif insuffisant |
| Jonquière | 1 h | 488 | 162 (18) | -0,023 | [-0,038 ; -0,010] | 0,027 | 1,03 | **candidate**, désactivée |
| Jonquière | 3 h | 479 | 158 (18) | -0,045 | [-0,070 ; -0,023] | 0,061 | 0,91 | refusée : fiabilité insuffisante |
| Jonquière | 6 h | 467 | 151 (17) | -0,044 | [-0,079 ; -0,012] | 0,095 | 0,86 | refusée : fiabilité insuffisante |
| La Baie | 1 h | 490 | 52 (12) | +0,014 | [+0,001 ; +0,030] | 0,084 | 1,74 | refusée : moins bien que la méthode simple, effectif insuffisant, fiabilité insuffisante |
| La Baie | 3 h | 480 | 52 (12) | +0,009 | [-0,003 ; +0,025] | 0,071 | 1,65 | refusée : gain non démontré, effectif insuffisant, fiabilité insuffisante |
| La Baie | 6 h | 468 | 52 (12) | +0,011 | [+0,001 ; +0,025] | 0,070 | 1,54 | refusée : moins bien que la méthode simple, effectif insuffisant, fiabilité insuffisante |

Avec des blocs de 48 heures au lieu de 24, aucun de ces verdicts sur l'écart de Brier ne change.

## 5. Score de Brier et aire précision-rappel

Plus le score de Brier est bas, mieux c'est. Compétence : gain relatif sur la fréquence historique, 0 pour un score égal, 1 pour un score parfait.

| Hôpital | Horizon | Fréquence historique | Persistance | Persistance calibrée | LightGBM | Meilleure simple (validation) | Compétence LightGBM | Compétence persistance | Compétence persistance calibrée |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| Chicoutimi | 1 h | 0,067 | 0,021 | 0,023 | 0,018 | persistance calibrée | +0,72 | +0,69 | +0,66 |
| Chicoutimi | 3 h | 0,068 | 0,042 | 0,046 | 0,033 | persistance calibrée | +0,52 | +0,38 | +0,32 |
| Chicoutimi | 6 h | 0,071 | 0,067 | 0,066 | 0,049 | fréquence historique | +0,31 | +0,06 | +0,08 |
| Jonquière | 1 h | 0,287 | 0,094 | 0,097 | 0,074 | persistance calibrée | +0,74 | +0,67 | +0,66 |
| Jonquière | 3 h | 0,286 | 0,203 | 0,188 | 0,143 | persistance calibrée | +0,50 | +0,29 | +0,34 |
| Jonquière | 6 h | 0,281 | 0,313 | 0,238 | 0,194 | persistance calibrée | +0,31 | -0,11 | +0,15 |
| La Baie | 1 h | 0,097 | 0,078 | 0,061 | 0,075 | persistance calibrée | +0,23 | +0,20 | +0,37 |
| La Baie | 3 h | 0,099 | 0,142 | 0,091 | 0,100 | persistance calibrée | -0,02 | -0,44 | +0,08 |
| La Baie | 6 h | 0,101 | 0,167 | 0,099 | 0,110 | persistance calibrée | -0,09 | -0,65 | +0,03 |

Aire sous la courbe précision-rappel. Un tirage au hasard donnerait la part des dépassements. Les deux persistances ont la même aire, car elles classent les heures de la même façon.

| Hôpital | Horizon | Part des dépassements | Fréquence historique | Persistance | LightGBM |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chicoutimi | 1 h | 0,07 | 0,07 | 0,74 | 0,92 |
| Chicoutimi | 3 h | 0,07 | 0,08 | 0,52 | 0,74 |
| Chicoutimi | 6 h | 0,08 | 0,08 | 0,34 | 0,54 |
| Jonquière | 1 h | 0,33 | 0,39 | 0,78 | 0,92 |
| Jonquière | 3 h | 0,33 | 0,37 | 0,58 | 0,74 |
| Jonquière | 6 h | 0,32 | 0,36 | 0,43 | 0,55 |
| La Baie | 1 h | 0,11 | 0,11 | 0,45 | 0,67 |
| La Baie | 3 h | 0,11 | 0,12 | 0,18 | 0,28 |
| La Baie | 6 h | 0,11 | 0,12 | 0,13 | 0,17 |

LightGBM classe mieux les heures que toutes les méthodes simples dans les neuf cas. À La Baie, ce bon classement ne suffit pas : les probabilités annoncées y sont trop hautes.

## 6. Faux positifs et rappel

Le taux de faux positifs est la part des heures sans dépassement qui ont reçu une alerte. « Annoncés d'avance » compte les dépassements signalés alors que l'occupation ne dépassait pas 100 % à l'origine.

| Hôpital | Horizon | Seuil | Alertes | Faux positifs (taux) | Rappel | Précision | Annoncés d'avance | Faux positifs, persistance | Rappel, persistance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Chicoutimi | 1 h | 0,55 | 32 | 4 (1 %) | 82 % | 88 % | 0 sur 5 | 5 (1 %) | 85 % |
| Chicoutimi | 3 h | 0,30 | 39 | 14 (3 %) | 74 % | 64 % | 1 sur 10 | 10 (2 %) | 71 % |
| Chicoutimi | 6 h | 0,15 | 64 | 39 (9 %) | 71 % | 39 % | 6 sur 16 | 15 (4 %) | 54 % |
| Jonquière | 1 h | 0,70 | 141 | 16 (5 %) | 77 % | 89 % | 0 sur 23 | 23 (7 %) | 86 % |
| Jonquière | 3 h | 0,50 | 128 | 33 (10 %) | 60 % | 74 % | 4 sur 48 | 49 (15 %) | 70 % |
| Jonquière | 6 h | 0,40 | 129 | 57 (18 %) | 48 % | 56 % | 8 sur 71 | 75 (24 %) | 53 % |
| La Baie | 1 h | 0,75 | 31 | 7 (2 %) | 46 % | 77 % | 0 sur 18 | 20 (5 %) | 65 % |
| La Baie | 3 h | 0,55 | 21 | 12 (3 %) | 17 % | 43 % | 0 sur 35 | 33 (8 %) | 33 % |
| La Baie | 6 h | 0,30 | 70 | 58 (14 %) | 23 % | 17 % | 3 sur 42 | 36 (9 %) | 19 % |

- À Jonquière à 1 heure, l'alerte se trompe un peu moins souvent que la persistance, mais elle manque plus de dépassements.
- Les dépassements annoncés d'avance sont rares partout. Le meilleur cas, 6 sur 16 à Chicoutimi à 6 heures, se paie de 39 fausses alertes.

## 7. Fiabilité

LightGBM sur le test. « Annoncé » est la probabilité moyenne de la tranche, « observé » la part réelle de dépassements. Une tranche de quelques heures ne dit rien à elle seule.

### Chicoutimi

| Tranche | 1 h : n | annoncé | observé | 3 h : n | annoncé | observé | 6 h : n | annoncé | observé |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0,0 à 0,1 | 410 | 0,01 | 0,00 | 385 | 0,01 | 0,01 | 367 | 0,02 | 0,02 |
| 0,1 à 0,2 | 22 | 0,16 | 0,05 | 35 | 0,14 | 0,11 | 50 | 0,14 | 0,08 |
| 0,2 à 0,3 | 4 | 0,29 | 0,00 | 16 | 0,25 | 0,12 | 16 | 0,24 | 0,31 |
| 0,3 à 0,4 | 12 | 0,34 | 0,08 | 6 | 0,35 | 0,33 | 5 | 0,34 | 0,60 |
| 0,4 à 0,5 | 3 | 0,45 | 0,33 | 10 | 0,43 | 0,40 | 12 | 0,45 | 0,42 |
| 0,5 à 0,6 | 3 | 0,53 | 0,33 | 1 | 0,59 | 1,00 | 2 | 0,54 | 1,00 |
| 0,6 à 0,7 | 5 | 0,66 | 0,80 | 5 | 0,64 | 0,80 | 6 | 0,65 | 0,50 |
| 0,7 à 0,8 | 3 | 0,74 | 0,33 | 5 | 0,74 | 0,80 | 2 | 0,77 | 0,50 |
| 0,8 à 0,9 | 3 | 0,86 | 1,00 | 7 | 0,83 | 0,71 | 1 | 0,84 | 1,00 |
| 0,9 à 1,0 | 20 | 0,97 | 1,00 | 5 | 0,97 | 1,00 | 2 | 0,92 | 1,00 |

### Jonquière

| Tranche | 1 h : n | annoncé | observé | 3 h : n | annoncé | observé | 6 h : n | annoncé | observé |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0,0 à 0,1 | 258 | 0,01 | 0,02 | 205 | 0,02 | 0,06 | 146 | 0,03 | 0,16 |
| 0,1 à 0,2 | 21 | 0,16 | 0,14 | 46 | 0,14 | 0,22 | 72 | 0,14 | 0,14 |
| 0,2 à 0,3 | 11 | 0,21 | 0,18 | 24 | 0,25 | 0,33 | 56 | 0,25 | 0,29 |
| 0,3 à 0,4 | 0 |  |  | 43 | 0,36 | 0,40 | 64 | 0,34 | 0,47 |
| 0,4 à 0,5 | 0 |  |  | 33 | 0,45 | 0,45 | 47 | 0,44 | 0,51 |
| 0,5 à 0,6 | 36 | 0,50 | 0,33 | 34 | 0,56 | 0,71 | 34 | 0,55 | 0,44 |
| 0,6 à 0,7 | 21 | 0,68 | 0,67 | 23 | 0,64 | 0,57 | 6 | 0,66 | 0,17 |
| 0,7 à 0,8 | 16 | 0,73 | 0,62 | 21 | 0,75 | 0,67 | 12 | 0,73 | 0,83 |
| 0,8 à 0,9 | 42 | 0,84 | 0,83 | 13 | 0,87 | 0,92 | 17 | 0,85 | 0,82 |
| 0,9 à 1,0 | 83 | 0,97 | 0,96 | 37 | 0,97 | 0,86 | 13 | 0,94 | 0,62 |

### La Baie

| Tranche | 1 h : n | annoncé | observé | 3 h : n | annoncé | observé | 6 h : n | annoncé | observé |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0,0 à 0,1 | 274 | 0,01 | 0,00 | 243 | 0,04 | 0,03 | 148 | 0,05 | 0,07 |
| 0,1 à 0,2 | 93 | 0,13 | 0,06 | 48 | 0,15 | 0,15 | 169 | 0,14 | 0,14 |
| 0,2 à 0,3 | 3 | 0,23 | 0,67 | 74 | 0,24 | 0,12 | 81 | 0,25 | 0,07 |
| 0,3 à 0,4 | 0 |  |  | 48 | 0,35 | 0,19 | 43 | 0,34 | 0,16 |
| 0,4 à 0,5 | 3 | 0,48 | 0,33 | 36 | 0,44 | 0,25 | 18 | 0,45 | 0,11 |
| 0,5 à 0,6 | 63 | 0,50 | 0,14 | 13 | 0,53 | 0,15 | 6 | 0,54 | 0,33 |
| 0,6 à 0,7 | 10 | 0,68 | 0,50 | 10 | 0,65 | 0,50 | 3 | 0,63 | 0,33 |
| 0,7 à 0,8 | 20 | 0,74 | 0,45 | 7 | 0,73 | 0,43 | 0 |  |  |
| 0,8 à 0,9 | 13 | 0,87 | 0,77 | 0 |  |  | 0 |  |  |
| 0,9 à 1,0 | 11 | 0,94 | 0,91 | 1 | 0,95 | 0,00 | 0 |  |  |

Les mêmes tableaux pour la méthode simple de référence sont dans [resultats.json](resultats.json).

## 8. Limites

- **Une seule période de test**, 23 jours en novembre. Neuf combinaisons sont jugées à la fois : une réussite isolée est moins solide qu'elle n'en a l'air.
- **Le niveau a changé à Jonquière.** La part des dépassements y passe de 7 % à l'entraînement et à la validation à 33 % au test. Les fréquences apprises sur le passé y sont donc trop basses, ce qui avantage LightGBM. Le gain à 1 heure tient aussi contre la persistance simple, qui n'apprend rien : intervalle de [-0,035 ; -0,007].
- **Une période déjà lue.** Le comparatif du 12 décembre avait déjà mesuré les erreurs de LightGBM sur ce test, et la hausse du niveau à Jonquière était connue avant d'écrire la règle. Aucun réglage du modèle n'a été changé ici.
- **Des seuils appris sur peu de cas** : 17 à 37 heures de dépassement par hôpital dans la seconde moitié de la validation.
- **Modèle figé** pendant les 23 jours. En service, il est réappris chaque semaine.
- **Le cas du taux à 100 % juste.** Quand le dernier relevé vaut 100, la médiane prévue à 1 heure est souvent 100 aussi, et la méthode répond alors environ 0,5. C'est trop : ces heures sont suivies d'un dépassement dans 14 % des cas à La Baie (63 heures) et 33 % à Jonquière (36 heures). Les taux étant entiers, placer la limite à 100,5 serait plus juste. Sur la validation, le Brier moyen passerait seulement de 0,0669 à 0,0661. L'idée est venue après la lecture du test : elle n'a pas été appliquée ni mesurée sur le test.
- **Portée du refus à La Baie.** Il vise cette façon de tirer la probabilité, pas toute alerte possible.
- **Autre signal de prudence** : le [rejeu du 20 décembre](../rejeu_20261220/README.md) montrait que LightGBM ne fait pas mieux que le dernier relevé connu à 1 et 3 heures sur une semaine plus récente.
- **Rétrospectif.** L'heure de première diffusion des valeurs historiques est inconnue. L'ordre entre la règle et le test est attesté par les heures et l'empreinte inscrites dans les fichiers, pas par un dépôt externe.

## 9. Ce qu'il faudrait pour l'activer

1. Refaire la mesure sur des prévisions scellées avant leur échéance. Le modèle en ombre inscrit déjà q10, q50 et q90 de l'occupation au registre : la probabilité peut en être tirée sans rien émettre de plus.
2. Garder la même règle, avec au moins 100 heures de chaque classe sur 10 journées pour chaque combinaison. Si la limite passe à 100,5 ou si l'approche change, refaire les choix et les seuils avant de regarder ces nouvelles prévisions.
3. Montrer aussi que l'alerte annonce des dépassements avant qu'ils commencent. Cette condition manque à la règle actuelle ; elle est à fixer avant la prochaine lecture.
4. Une décision du titulaire. D'ici là, rien ne s'affiche.

## 10. Reproduire

Fichiers : [choix.json](choix.json) (règle, méthode de référence, approche, seuils) et [resultats.json](resultats.json) (toutes les mesures du test).

```powershell
$env:OMP_NUM_THREADS = "1"
.venv\Scripts\python.exe -m ml.evaluation.alert choose --archives boussole=CHEMIN\boussole.csv github=CHEMIN\github.csv --allow-real-data --out DOSSIER
.venv\Scripts\python.exe -m ml.evaluation.alert judge --archives boussole=CHEMIN\boussole.csv github=CHEMIN\github.csv --allow-real-data --out DOSSIER
.venv\Scripts\python.exe -m ml.evaluation.alert noise
.venv\Scripts\python.exe -m pytest tests\test_alert.py -q
```

Prendre un dossier neuf : `choose` refuse de refaire les choix là où le test a déjà été lu. `choose` prend 12 secondes et `judge` 16 secondes sur le poste. `noise` refait la simulation de la section 2. Les scores de Brier de LightGBM et de la persistance, les effectifs, les faux positifs et les dépassements signalés ont été recalculés par un second programme, écrit à part, qui relit directement les fichiers CSV : les neuf combinaisons concordent. `judge` a été relancé une fois avec les mêmes choix, pour uniformiser les fins de ligne des fichiers : toutes les mesures sont identiques.
