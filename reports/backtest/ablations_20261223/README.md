# Ablations de LightGBM : calendrier, retards longs, autres hôpitaux et météo

**23 décembre 2026.** Exigence F18, et preuve attendue pour F08. Disponibilité **reconstruite** (`availability=reconstructed`) : les archives hospitalières et les relevés météo ont été relus après coup. Ces résultats ne valident aucune prévision prospective.

## Sommaire

1. [En bref](#1-en-bref)
2. [Les variantes](#2-les-variantes)
3. [Protocole](#3-protocole)
4. [Résultats](#4-résultats)
5. [Météo : la garder ou l'écarter](#5-météo--la-garder-ou-lécarter)
6. [Contrôles](#6-contrôles)
7. [Limites](#7-limites)
8. [Ce que ces mesures permettent de décider](#8-ce-que-ces-mesures-permettent-de-décider)
9. [Reproduire](#9-reproduire)

## 1. En bref

- **La météo ne mérite pas de connecteur en service.** À 1, 3 et 6 heures, sur 27 combinaisons (3 mesures, 3 hôpitaux, 3 horizons), elle fait mieux dans 1 cas, jeu égal dans 25 et moins bien dans 1. L'erreur moyenne est multipliée par 1,002 au test et par 0,998 sur la validation : aucun effet mesurable.
- **Le calendrier est indispensable.** Sans lui, l'erreur monte de 6 % aux horizons du service : aucun cas mieux, 12 égal, 15 moins bien.
- **Les retards de la veille et de la semaine n'apportent rien de mesurable** une fois le calendrier présent : 2 cas mieux, 22 égal, 3 moins bien.
- **Les deux autres hôpitaux non plus** : 4 cas mieux, 22 égal, 1 moins bien, erreur multipliée par 1,002 au test et par 1,009 sur la validation.
- Changer seulement la graine aléatoire du modèle complet produit déjà 1 à 2 cas mieux et 2 à 6 cas moins bien sur 27, avec une erreur multipliée par 1,005 à 1,008 au test. L'effet moyen des retards longs, des autres hôpitaux et de la météo ne dépasse pas ce bruit.
- Le modèle complet retrouve exactement les 90 erreurs moyennes du [comparatif du 12 décembre](../apprentissage_classique_20261212/README.md) (écart nul).

## 2. Les variantes

Toutes suivent la recette de [`ml/classical/boosting.py`](../../../ml/classical/boosting.py), avec les mêmes hyperparamètres. Seules les colonnes changent.

| Variante | Ce qui change |
| --- | --- |
| Complet | Les 21 variables actuelles. C'est la référence de l'ablation |
| Sans calendrier | Retire l'heure, le jour et la fin de semaine de la cible, et l'heure de l'origine |
| Sans retards longs | Retire la valeur de la même heure que la cible la veille et la semaine passée, et la valeur 24 heures avant l'origine |
| Sans retards longs ni statistiques | Retire en plus les moyennes sur 24 et 168 heures, l'écart-type, le minimum, le maximum et le nombre d'heures manquantes sur 24 heures |
| Avec les deux autres hôpitaux | Ajoute, pour chacun et pour la même mesure, la dernière valeur connue (6 heures au plus), la valeur 3 heures plus tôt et la moyenne sur 24 heures |
| Avec la météo de Bagotville | Ajoute la température, son écart sur 24 heures et sa moyenne sur 24 heures, l'humidité, les précipitations sur 6 et 24 heures, la vitesse du vent |
| Autre graine (3 fois) | Rien d'autre que le hasard de l'apprentissage. Mesure le bruit |

À 12 et 24 heures, retirer la valeur de la veille ne la fait pas disparaître : c'est aussi le retard de 12 heures dans le premier cas, la dernière valeur connue dans le second.

## 3. Protocole

- **Mêmes origines et même découpage** que le comparatif du 12 décembre : origines d'entraînement jusqu'au 16 octobre, de validation du 17 octobre au 8 novembre, de test du 9 novembre au 1er décembre. Horizons de 1, 3, 6, 12 et 24 heures. Le service prévoit à 1, 3 et 6 heures : ce sont ces 27 combinaisons qui comptent pour la décision.
- **Comparaison appariée** : pour chaque hôpital, mesure et horizon, seules comptent les origines où tous les modèles ont prévu et où la valeur réelle existe. Lecture principale : origines dont la fenêtre de 168 heures est complète, soit 177 couples par horizon à Chicoutimi et 374 ou 376 à Jonquière et à La Baie.
- **Verdict** : « mieux » ou « moins bien » si l'intervalle à 90 % de l'écart d'erreur, par blocs de 24 heures et 2 000 tirages, exclut zéro. Sinon « égal ». Avec un tel intervalle, le hasard seul donne environ 1 cas sur 20 dans chaque sens.
- **Rapport** : erreur absolue moyenne de la variante divisée par celle du modèle complet, en moyenne géométrique. Au-dessus de 1, la variante se trompe davantage. « En validation » désigne la seconde moitié de la validation, que l'arrêt anticipé n'a pas vue.
- **Règle fixée avant le calcul**, dans le code : la météo mérite un connecteur si, aux horizons du service, elle réduit l'erreur d'au moins 2 % sur la validation et sur le test, avec plus de cas mieux que de cas moins bien. Le seuil vaut environ trois fois le bruit des graines mesuré le 12 décembre (0,7 % au plus).
- Dans cette étude, le test a servi une seule fois : aucune variante, variable ou règle n'a changé après sa lecture. La même période avait déjà servi au comparatif du 12 décembre.

**Relevés météo.** Observations horaires d'Environnement et Changement climatique Canada (ECCC), station Bagotville Airport (7060390), d'août à décembre 2026, lues dans la collection publique `climate-hourly`. [Droits et qualité](../../data_audit/meteo/qualification.md) vérifiés le 3 décembre. Aucune heure ne manque sur les 2 723 heures étudiées.

**Délai.** Une observation n'est lisible que deux heures au moins après son heure ; plus récente ou future, le code la refuse. Les archives hospitalières étiquettent chaque lot à l'heure pile (celui de 04 h 50 porte 04 h 00) : le délai réel est donc un peu plus long.

## 4. Résultats

### Horizons du service : 1, 3 et 6 heures (27 combinaisons)

| Variante | Mieux | Égal | Moins bien | Rapport au test | Rapport en validation |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sans calendrier | 0 | 12 | 15 | 1,060 | 1,071 |
| Sans retards longs (veille, semaine) | 2 | 22 | 3 | 1,003 | 0,997 |
| Sans retards longs ni statistiques de 24 et 168 heures | 1 | 23 | 3 | 0,995 | 0,991 |
| Avec les deux autres hôpitaux | 4 | 22 | 1 | 1,002 | 1,009 |
| Avec la météo de Bagotville | 1 | 25 | 1 | 1,002 | 0,998 |
| Complet, autre graine (1) | 2 | 23 | 2 | 1,005 | 0,997 |
| Complet, autre graine (2) | 2 | 19 | 6 | 1,006 | 0,999 |
| Complet, autre graine (3) | 1 | 22 | 4 | 1,008 | 1,000 |

### Tous les horizons, avec 12 et 24 heures (45 combinaisons)

| Variante | Mieux | Égal | Moins bien | Rapport au test | Rapport en validation |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sans calendrier | 0 | 22 | 23 | 1,058 | 1,065 |
| Sans retards longs (veille, semaine) | 4 | 37 | 4 | 1,006 | 1,003 |
| Sans retards longs ni statistiques de 24 et 168 heures | 6 | 34 | 5 | 0,989 | 0,999 |
| Avec les deux autres hôpitaux | 4 | 37 | 4 | 1,007 | 1,005 |
| Avec la météo de Bagotville | 5 | 37 | 3 | 1,002 | 1,012 |
| Complet, autre graine (1) | 2 | 38 | 5 | 1,007 | 1,002 |
| Complet, autre graine (2) | 2 | 34 | 9 | 1,008 | 1,001 |
| Complet, autre graine (3) | 2 | 34 | 9 | 1,009 | 1,001 |

### Rapport au test par horizon

| Variante | 1 h | 3 h | 6 h | 12 h | 24 h |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sans calendrier | 1,036 | 1,060 | 1,086 | 1,065 | 1,043 |
| Sans retards longs (veille, semaine) | 1,001 | 1,003 | 1,007 | 1,003 | 1,016 |
| Sans retards longs ni statistiques de 24 et 168 heures | 0,999 | 0,992 | 0,994 | 0,966 | 0,993 |
| Avec les deux autres hôpitaux | 0,997 | 0,999 | 1,012 | 1,001 | 1,025 |
| Avec la météo de Bagotville | 1,003 | 1,001 | 1,001 | 0,985 | 1,020 |
| Complet, autre graine (1) | 1,000 | 1,005 | 1,012 | 1,007 | 1,013 |
| Complet, autre graine (2) | 1,000 | 1,005 | 1,014 | 1,004 | 1,016 |
| Complet, autre graine (3) | 1,005 | 1,005 | 1,014 | 1,001 | 1,021 |

### Écart moyen d'erreur par mesure, horizons du service

Moyenne simple des 9 combinaisons de chaque mesure. Un signe plus veut dire que la variante se trompe davantage.

| Variante | En attente (patients) | Présents (patients) | Occupation (points) |
| --- | ---: | ---: | ---: |
| Sans calendrier | +0,29 | +0,32 | +0,33 |
| Sans retards longs (veille, semaine) | -0,01 | +0,03 | +0,05 |
| Sans retards longs ni statistiques de 24 et 168 heures | -0,04 | -0,04 | +0,02 |
| Avec les deux autres hôpitaux | +0,02 | +0,05 | -0,02 |
| Avec la météo de Bagotville | +0,01 | +0,03 | -0,10 |
| Complet, autre graine (1) | +0,01 | +0,08 | -0,04 |
| Complet, autre graine (2) | +0,02 | +0,07 | +0,01 |
| Complet, autre graine (3) | +0,01 | +0,07 | +0,11 |

### Seconde lecture : toutes les origines de test, trous compris

Horizons du service (27 combinaisons) :

| Variante | Mieux | Égal | Moins bien | Rapport au test | Rapport en validation |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sans calendrier | 0 | 6 | 21 | 1,057 | 1,071 |
| Sans retards longs (veille, semaine) | 4 | 21 | 2 | 1,000 | 0,997 |
| Sans retards longs ni statistiques de 24 et 168 heures | 4 | 20 | 3 | 0,989 | 0,991 |
| Avec les deux autres hôpitaux | 4 | 21 | 2 | 0,992 | 1,009 |
| Avec la météo de Bagotville | 2 | 24 | 1 | 1,002 | 0,998 |
| Complet, autre graine (1) | 3 | 20 | 4 | 1,005 | 0,997 |
| Complet, autre graine (2) | 4 | 17 | 6 | 1,004 | 0,999 |
| Complet, autre graine (3) | 2 | 20 | 5 | 1,003 | 1,000 |

Tous les horizons (45 combinaisons) :

| Variante | Mieux | Égal | Moins bien | Rapport au test | Rapport en validation |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sans calendrier | 0 | 13 | 32 | 1,056 | 1,065 |
| Sans retards longs (veille, semaine) | 4 | 35 | 6 | 1,004 | 1,003 |
| Sans retards longs ni statistiques de 24 et 168 heures | 11 | 30 | 4 | 0,982 | 0,999 |
| Avec les deux autres hôpitaux | 4 | 36 | 5 | 0,997 | 1,005 |
| Avec la météo de Bagotville | 7 | 35 | 3 | 0,999 | 1,012 |
| Complet, autre graine (1) | 3 | 34 | 8 | 1,005 | 1,002 |
| Complet, autre graine (2) | 6 | 27 | 12 | 1,005 | 1,001 |
| Complet, autre graine (3) | 3 | 32 | 10 | 1,006 | 1,001 |

**À retenir**

- Le calendrier est le seul groupe dont le retrait dégrade nettement les prévisions, et l'effet grandit de 1 à 6 heures (4 %, 6 %, puis 9 %).
- Retirer toute la mémoire longue ne coûte rien et semble même aider au test sur les horizons longs (rapport de 0,982 sur toutes les origines, 11 cas mieux et 4 moins bien). La validation ne le confirme pas (0,999) : c'est une piste à revoir sur une autre période, pas un changement à faire.
- Les trois autres graines font un peu moins bien que la graine du service au test (0,3 à 0,9 %), pas sur la validation. L'intervalle par blocs ne tient pas compte de ce hasard d'apprentissage : un verdict isolé ne prouve donc rien.

## 5. Météo : la garder ou l'écarter

**Décision selon la règle : non, pas de connecteur en service.**

| Condition, horizons du service | Exigé | Mesuré | Remplie |
| --- | --- | --- | --- |
| Rapport en validation | 0,980 au plus | 0,998 | Non |
| Rapport au test | 0,980 au plus | 1,002 | Non |
| Plus de cas mieux que de cas moins bien | Oui | 1 contre 1 | Non |

- Sur les 45 combinaisons, la météo fait mieux dans 5 cas et moins bien dans 3, avec une erreur multipliée par 1,002 au test et par 1,012 sur la validation.
- Les gains sont surtout à 12 heures (rapport de 0,985), les pertes à 24 heures à Chicoutimi : 18 % d'erreur en plus sur les patients en attente, 9 % sur l'occupation. Ces deux horizons ne sont pas ceux du service.
- Même avec des relevés sans aucun trou, plus favorables que ceux d'un service réel, le gain est nul.

Détail des 45 combinaisons, erreurs en patients ou en points de pourcentage :

| Mesure | Hôpital | h | n | Erreur du modèle complet | Erreur avec la météo | Écart, intervalle à 90 % | Verdict |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| Patients en attente | Chicoutimi | 1 | 177 | 2,40 | 2,42 | +0,013 [-0,058 ; +0,055] | égal |
| Patients en attente | Chicoutimi | 3 | 177 | 3,95 | 4,01 | +0,056 [-0,113 ; +0,166] | égal |
| Patients en attente | Chicoutimi | 6 | 177 | 5,59 | 5,54 | -0,052 [-0,281 ; +0,140] | égal |
| Patients en attente | Chicoutimi | 12 | 177 | 7,05 | 6,79 | -0,267 [-0,587 ; -0,031] | mieux |
| Patients en attente | Chicoutimi | 24 | 177 | 7,26 | 8,59 | +1,335 [+0,420 ; +2,554] | moins bien |
| Patients en attente | Jonquière | 1 | 376 | 1,73 | 1,76 | +0,025 [-0,037 ; +0,057] | égal |
| Patients en attente | Jonquière | 3 | 374 | 3,09 | 3,11 | +0,018 [-0,022 ; +0,079] | égal |
| Patients en attente | Jonquière | 6 | 374 | 4,09 | 4,09 | +0,005 [-0,188 ; +0,168] | égal |
| Patients en attente | Jonquière | 12 | 374 | 4,93 | 4,96 | +0,024 [-0,297 ; +0,327] | égal |
| Patients en attente | Jonquière | 24 | 374 | 4,89 | 5,09 | +0,199 [-0,181 ; +0,606] | égal |
| Patients en attente | La Baie | 1 | 376 | 1,49 | 1,49 | -0,000 [-0,038 ; +0,028] | égal |
| Patients en attente | La Baie | 3 | 374 | 2,43 | 2,46 | +0,031 [-0,056 ; +0,088] | égal |
| Patients en attente | La Baie | 6 | 374 | 2,88 | 2,85 | -0,036 [-0,147 ; +0,046] | égal |
| Patients en attente | La Baie | 12 | 374 | 3,08 | 3,05 | -0,024 [-0,168 ; +0,166] | égal |
| Patients en attente | La Baie | 24 | 374 | 2,87 | 2,95 | +0,082 [-0,174 ; +0,270] | égal |
| Patients présents | Chicoutimi | 1 | 177 | 2,86 | 2,81 | -0,046 [-0,071 ; -0,003] | mieux |
| Patients présents | Chicoutimi | 3 | 177 | 5,50 | 5,38 | -0,124 [-0,369 ; +0,020] | égal |
| Patients présents | Chicoutimi | 6 | 177 | 6,91 | 6,89 | -0,016 [-0,197 ; +0,180] | égal |
| Patients présents | Chicoutimi | 12 | 177 | 7,95 | 7,72 | -0,228 [-1,088 ; +0,482] | égal |
| Patients présents | Chicoutimi | 24 | 177 | 9,52 | 9,16 | -0,366 [-0,885 ; -0,132] | mieux |
| Patients présents | Jonquière | 1 | 376 | 2,12 | 2,13 | +0,014 [-0,011 ; +0,028] | égal |
| Patients présents | Jonquière | 3 | 374 | 3,80 | 3,82 | +0,020 [-0,087 ; +0,116] | égal |
| Patients présents | Jonquière | 6 | 374 | 5,21 | 5,55 | +0,337 [+0,069 ; +0,569] | moins bien |
| Patients présents | Jonquière | 12 | 374 | 6,74 | 6,50 | -0,235 [-0,441 ; -0,025] | mieux |
| Patients présents | Jonquière | 24 | 374 | 6,41 | 6,25 | -0,157 [-0,612 ; +0,278] | égal |
| Patients présents | La Baie | 1 | 376 | 1,88 | 1,88 | -0,001 [-0,038 ; +0,047] | égal |
| Patients présents | La Baie | 3 | 374 | 2,94 | 2,97 | +0,029 [-0,063 ; +0,132] | égal |
| Patients présents | La Baie | 6 | 374 | 3,38 | 3,44 | +0,062 [-0,048 ; +0,137] | égal |
| Patients présents | La Baie | 12 | 374 | 3,42 | 3,34 | -0,079 [-0,220 ; +0,057] | égal |
| Patients présents | La Baie | 24 | 374 | 3,76 | 3,62 | -0,131 [-0,327 ; +0,108] | égal |
| Occupation des civières | Chicoutimi | 1 | 177 | 4,39 | 4,44 | +0,053 [-0,007 ; +0,125] | égal |
| Occupation des civières | Chicoutimi | 3 | 177 | 8,29 | 8,26 | -0,029 [-0,158 ; +0,118] | égal |
| Occupation des civières | Chicoutimi | 6 | 177 | 11,22 | 11,04 | -0,181 [-0,663 ; +0,118] | égal |
| Occupation des civières | Chicoutimi | 12 | 177 | 15,55 | 15,31 | -0,239 [-1,152 ; +0,524] | égal |
| Occupation des civières | Chicoutimi | 24 | 177 | 13,31 | 14,54 | +1,230 [+0,285 ; +2,870] | moins bien |
| Occupation des civières | Jonquière | 1 | 376 | 7,27 | 7,28 | +0,007 [-0,001 ; +0,015] | égal |
| Occupation des civières | Jonquière | 3 | 374 | 13,06 | 12,98 | -0,085 [-0,208 ; +0,024] | égal |
| Occupation des civières | Jonquière | 6 | 374 | 16,07 | 15,79 | -0,281 [-0,639 ; +0,084] | égal |
| Occupation des civières | Jonquière | 12 | 374 | 19,14 | 18,79 | -0,350 [-0,712 ; -0,011] | mieux |
| Occupation des civières | Jonquière | 24 | 374 | 21,04 | 20,57 | -0,469 [-1,478 ; +0,186] | égal |
| Occupation des civières | La Baie | 1 | 376 | 11,09 | 11,15 | +0,060 [-0,153 ; +0,298] | égal |
| Occupation des civières | La Baie | 3 | 374 | 18,87 | 18,75 | -0,121 [-0,999 ; +0,452] | égal |
| Occupation des civières | La Baie | 6 | 374 | 21,68 | 21,35 | -0,326 [-1,177 ; +0,367] | égal |
| Occupation des civières | La Baie | 12 | 374 | 22,53 | 23,12 | +0,599 [-0,112 ; +1,426] | égal |
| Occupation des civières | La Baie | 24 | 374 | 24,08 | 23,45 | -0,628 [-1,621 ; +0,530] | égal |

## 6. Contrôles

- **Référence retrouvée.** Avant toute ablation, le modèle complet est comparé au comparatif du 12 décembre : mêmes couples, mêmes champions simples et écart nul sur les 90 erreurs moyennes (45 combinaisons, deux lectures). Le calcul s'arrête si l'écart dépasse un milliardième.
- **Pas de météo future.** Sur les vrais relevés, remplacer par 999 toutes les observations postérieures à une coupure du test, moins deux heures, laisse identiques les 603 prévisions antérieures. Les 885 suivantes changent toutes : le contrôle réagit bien. Fait sur les patients en attente à La Baie, à 1, 3 et 6 heures.
- **Lecture du brut.** Pour une origine réelle, les sept variables météo recalculées à la main depuis les réponses brutes sont égales à celles du module.
- **Archive et temps réel.** Le 2 décembre, les 24 relevés de l'archive sont identiques à ceux diffusés en temps réel (température, humidité, précipitations). Les 720 heures de novembre n'ont pas changé entre le 3 et le 23 décembre. L'archive est donc un bon substitut, sans preuve pour les autres mois.
- **Tests** : [`tests/test_ablations.py`](../../../tests/test_ablations.py), sur séries synthétiques et sans réseau. Délai, station, unité et empreinte refusés, trous conservés, alignement des hôpitaux, appariement, pertes conservées. Quatre défauts introduits exprès (délai retiré, lecture à l'origine, voisin lu une heure trop tard, appariement retiré) sont tous détectés.

## 7. Limites

- **Pas d'hiver.** Le modèle final est appris du 10 août au 8 novembre : 88 heures sous zéro, minimum de -6,3 °C. Le test compte 130 heures sous zéro, avec un minimum de -12,7 °C. L'effet d'un grand froid, d'une tempête ou du verglas n'est pas mesuré.
- **Une seule période de test**, 23 jours en novembre, trois hôpitaux d'une même région et une seule station pour les trois.
- **Rétrospectif.** L'heure réelle de diffusion des relevés hospitaliers et météo n'est pas prouvée. Le délai de deux heures est une précaution, pas une mesure.
- **Autres hôpitaux** : le calcul suppose que les trois hôpitaux paraissent dans le même lot, donc au même moment.
- **LightGBM seulement.** Un autre modèle, ou des prévisions météo au lieu d'observations, pourrait donner un autre résultat. Aucune source de prévisions météo n'est qualifiée.
- Les combinaisons ne sont pas indépendantes : mêmes journées, hôpitaux voisins, mesures liées.

## 8. Ce que ces mesures permettent de décider

- **F08, météo** : désactivation motivée. Les sources d'ECCC restent qualifiées pour l'analyse et désactivées en service. Rien n'est perdu à attendre : l'archive d'ECCC permettra de refaire ce calcul après un hiver complet, par exemple en avril 2027, avec la même règle.
- **F18, ablations** : mesurées sur les mêmes origines, gains négatifs compris.
- **Modèle en ombre** : aucun changement. Le calendrier reste, les autres hôpitaux n'entrent pas, le retrait de la mémoire longue est à revoir sur une autre période.

## 9. Reproduire

Python 3.12 et dépendances de [`ml/classical/requirements.txt`](../../../ml/classical/requirements.txt). Code : [`ml/evaluation/ablations.py`](../../../ml/evaluation/ablations.py). Calcul de 1 à 3 minutes par mesure sur le poste.

Relevés météo, un appel par mois. Les réponses brutes et leur journal restent hors de Git ; leurs empreintes SHA-256 sont reprises dans les résultats de chaque mesure :

```powershell
$env:PYTHONUTF8 = "1"
$env:OMP_NUM_THREADS = "4"
.venv\Scripts\python.exe -m ml.evaluation.ablations weather --out reports\data_audit\meteo\raw\ablations_20261223
```

Une mesure à la fois (`patients_waiting`, `patients_present`, puis `occupancy_pct`) :

```powershell
.venv\Scripts\python.exe -m ml.evaluation.ablations run --archives boussole=CHEMIN\boussole.csv github=CHEMIN\github.csv --metric patients_waiting --weather reports\data_audit\meteo\raw\ablations_20261223 --reference reports\backtest\apprentissage_classique_20261212 --allow-real-data --out reports\backtest\ablations_20261223
```

Synthèse et décision, une fois les trois mesures calculées :

```powershell
.venv\Scripts\python.exe -m ml.evaluation.ablations summary --out reports\backtest\ablations_20261223
```

Résultats complets : [patients_waiting.json](patients_waiting.json), [patients_present.json](patients_present.json), [occupancy_pct.json](occupancy_pct.json), [synthese.json](synthese.json). L'option `--allow-real-data` matérialise la décision du titulaire, donnée le 12 décembre 2026, de lancer les comparatifs G6 sur les archives réelles.

Données météo : Environnement et Changement climatique Canada, [licence](https://eccc-msc.github.io/open-data/licence/readme_fr/).
