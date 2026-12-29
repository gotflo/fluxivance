# Adapter Chronos-2 aux urgences du Québec

**29 décembre 2026.** Chronos-2 est un modèle de fondation d'Amazon : il arrive déjà appris, sur des séries très variées. Cette étude lui montre les archives publiques des urgences du Québec par la méthode LoRA (Low-Rank Adaptation, un réglage fin et léger), puis mesure ce que cela change pour Chicoutimi, Jonquière et La Baie.

Disponibilité **reconstruite** (`availability=reconstructed`) : ces résultats sont rétrospectifs et ne valident aucune prévision scellée d'avance.

## Sommaire

1. [En bref](#1-en-bref)
2. [Ce qui est comparé](#2-ce-qui-est-comparé)
3. [L'adaptation](#3-ladaptation)
4. [Protocole et règle](#4-protocole-et-règle)
5. [L'adaptation aide-t-elle Chronos-2 ?](#5-ladaptation-aide-t-elle-chronos-2-)
6. [Fait-il mieux que le modèle de service ?](#6-fait-il-mieux-que-le-modèle-de-service-)
7. [Intervalles](#7-intervalles)
8. [Décision](#8-décision)
9. [Contrôles](#9-contrôles)
10. [Limites](#10-limites)
11. [Reproduire](#11-reproduire)

## 1. En bref

- **L'adaptation marche.** Chronos-2 adapté se trompe moins que Chronos-2 tel quel : 4,7 % d'erreur en moins au test, 2,8 % sur les relevés reçus. Aucun des 27 cas n'est moins bon.
- **Elle ne suffit pas à changer de modèle.** Seul, Chronos-2 adapté fait à peu près jeu égal avec LightGBM. La moyenne des deux réduit l'erreur de 1,1 % au test. La règle, écrite avant le calcul, demandait 2 %.
- **Un signe à suivre.** Sur les relevés reçus du 13 au 29 décembre, cette moyenne gagne 2,1 % (8 cas mieux, 1 moins bien). Mais la moyenne avec Chronos-2 tel quel y gagne presque autant (2,0 %) : ce gain vient surtout de l'union de deux modèles différents, pas de l'adaptation.
- **Rien ne change sur le site.** LightGBM reste en ombre, et le dernier relevé connu reste la prévision affichée.

## 2. Ce qui est comparé

| Nom | Ce qu'il fait |
| --- | --- |
| Service | LightGBM, appris sur le seul hôpital, comme en ligne. C'est la référence |
| Tel quel | Chronos-2 sans apprentissage local |
| Adapté | Chronos-2 avec l'adaptateur appris sur les urgences du Québec |
| Moyenne avec tel quel, moyenne avec adapté | La moyenne des prévisions du service et de Chronos-2 |
| Témoin | Le même apprentissage avec un autre tirage au hasard. Il dit combien le hasard pèse et ne peut pas être retenu |

## 3. L'adaptation

LoRA ajoute au modèle de petites matrices apprises, sans toucher à ses poids : 1,2 million de paramètres, soit environ 1 % du modèle, dans un fichier de 4,9 Mo. Un seul adaptateur apprend les trois mesures de toutes les urgences des archives, soit 323 séries.

| Adaptateur | Vitesse | Meilleure perte de contrôle | Au pas | Durée |
| --- | ---: | ---: | ---: | ---: |
| archives, tirage 20261229 | 0,00001 | 1,864 (départ 1,920) | 2200 | 11 min |
| archives, tirage 20261229 | 0,0001 | 1,824 (départ 1,920) | 3000 | 13 min |
| archives, tirage 20261230 | 0,0001 | 1,821 (départ 1,920) | 2600 | 13 min |
| rejeu, tirage 20261229 | 0,0001 | 2,028 (départ 2,141) | 3000 | 14 min |
| rejeu, tirage 20261230 | 0,0001 | 2,026 (départ 2,141) | 2800 | 16 min |

La perte de contrôle se mesure toutes les 200 étapes, sur des fenêtres que l'adaptateur n'a pas apprises. L'apprentissage s'arrête après cinq mesures sans progrès, ou à 3 000 étapes. On garde la meilleure étape. Les pertes des archives et du rejeu portent sur des périodes différentes et ne se comparent pas entre elles.

Carte graphique : RTX 4060 du poste, 1,8 Go de mémoire au plus. Deux apprentissages tournaient en même temps, les durées en tiennent compte.

Code : [`ml/deep/lora.py`](../../../ml/deep/lora.py).

## 4. Protocole et règle

- **Mêmes origines et même découpage** que le [comparatif du 12 décembre](../apprentissage_classique_20261212/README.md) : entraînement jusqu'au 16 octobre, validation du 17 octobre au 8 novembre, test du 9 novembre au 1er décembre. Horizons du service : 1, 3 et 6 heures, soit 27 cas (3 hôpitaux, 3 mesures, 3 horizons).
- **Chaque période a un seul rôle.** L'adaptateur apprend sur l'entraînement. La première moitié de la validation choisit la vitesse d'apprentissage et l'étape. La seconde moitié choisit le candidat et règle les intervalles. Le test n'est lu qu'à la fin.
- **Rejeu.** Le même exercice est refait sur les relevés reçus par la plateforme : apprentissage arrêté le 13 décembre à 08 h UTC, prévisions du 13 au 29 décembre, avec les seules révisions connues à chaque instant.
- **Rapport** : erreur absolue moyenne divisée par celle de la référence, en moyenne géométrique. Sous 1, le candidat se trompe moins.
- **Verdict** : « mieux » ou « moins bien » si l'intervalle à 90 % de l'écart d'erreur, par blocs de 24 heures et 2 000 tirages, exclut zéro.

**Règle écrite dans le code avant le calcul :**

1. la vitesse d'apprentissage est celle dont la perte de contrôle est la plus basse ;
2. l'adaptation est utile si elle réduit l'erreur d'au moins 2 % en validation et au test face à Chronos-2 tel quel, avec plus de cas mieux que de cas moins bien, et si le rejeu le confirme ;
3. le meilleur candidat en validation doit remplir les mêmes conditions face au modèle de service.

Le code et la règle ont été enregistrés dans Git (`93957cd`) à 17 h 56 UTC. Le premier résultat a été calculé à 18 h 11. Des essais techniques avaient tourné avant, sans que leurs scores soient lus.

## 5. L'adaptation aide-t-elle Chronos-2 ?

Référence de cette section : Chronos-2 tel quel.

| Candidat | Rapport en validation |
| --- | ---: |
| Adapté | 0,967 |
| Témoin : adapté, autre tirage | 0,964 |

Au test, fenêtres de 168 heures complètes (lecture principale) :

| Candidat | Mieux | Égal | Moins bien | Rapport | 1 h | 3 h | 6 h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Adapté | 20 | 7 | 0 | 0,953 | 0,973 | 0,953 | 0,933 |
| Témoin : adapté, autre tirage | 22 | 5 | 0 | 0,951 | 0,970 | 0,952 | 0,932 |

Au test, toutes les origines, trous compris :

| Candidat | Mieux | Égal | Moins bien | Rapport | 1 h | 3 h | 6 h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Adapté | 16 | 11 | 0 | 0,959 | 0,973 | 0,962 | 0,943 |
| Témoin : adapté, autre tirage | 16 | 11 | 0 | 0,959 | 0,970 | 0,962 | 0,943 |

Sur les relevés reçus :

| Candidat | Mieux | Égal | Moins bien | Rapport | 1 h | 3 h | 6 h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Adapté | 11 | 16 | 0 | 0,972 | 0,976 | 0,975 | 0,966 |
| Témoin : adapté, autre tirage | 12 | 15 | 0 | 0,970 | 0,973 | 0,972 | 0,967 |

Le témoin donne presque les mêmes chiffres : le gain ne tient pas à un tirage chanceux.

## 6. Fait-il mieux que le modèle de service ?

Référence de cette section : LightGBM, le modèle de service.

| Candidat | Rapport en validation |
| --- | ---: |
| Tel quel | 1,066 |
| Adapté | 1,031 |
| Moyenne avec tel quel | 1,002 |
| Moyenne avec adapté | 0,991 |
| Témoin : adapté, autre tirage | 1,028 |

Au test, fenêtres complètes (lecture principale) :

| Candidat | Mieux | Égal | Moins bien | Rapport | 1 h | 3 h | 6 h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tel quel | 0 | 12 | 15 | 1,067 | 1,046 | 1,071 | 1,084 |
| Adapté | 0 | 23 | 4 | 1,017 | 1,018 | 1,021 | 1,011 |
| Moyenne avec tel quel | 1 | 23 | 3 | 1,006 | 1,004 | 1,008 | 1,005 |
| Moyenne avec adapté | 2 | 24 | 1 | 0,989 | 0,997 | 0,991 | 0,979 |
| Témoin : adapté, autre tirage | 0 | 24 | 3 | 1,014 | 1,014 | 1,019 | 1,010 |

Au test, toutes les origines, trous compris :

| Candidat | Mieux | Égal | Moins bien | Rapport | 1 h | 3 h | 6 h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tel quel | 0 | 12 | 15 | 1,032 | 1,031 | 1,029 | 1,037 |
| Adapté | 1 | 22 | 4 | 0,990 | 1,003 | 0,990 | 0,978 |
| Moyenne avec tel quel | 7 | 18 | 2 | 0,987 | 0,996 | 0,985 | 0,980 |
| Moyenne avec adapté | 9 | 17 | 1 | 0,974 | 0,988 | 0,973 | 0,962 |
| Témoin : adapté, autre tirage | 1 | 23 | 3 | 0,990 | 1,001 | 0,990 | 0,978 |

Sur les relevés reçus :

| Candidat | Mieux | Égal | Moins bien | Rapport | 1 h | 3 h | 6 h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tel quel | 2 | 17 | 8 | 1,028 | 1,041 | 1,016 | 1,028 |
| Adapté | 2 | 22 | 3 | 1,000 | 1,016 | 0,991 | 0,993 |
| Moyenne avec tel quel | 4 | 22 | 1 | 0,980 | 0,998 | 0,979 | 0,965 |
| Moyenne avec adapté | 8 | 18 | 1 | 0,979 | 0,995 | 0,977 | 0,964 |
| Témoin : adapté, autre tirage | 2 | 23 | 2 | 0,998 | 1,013 | 0,988 | 0,993 |

Face au dernier relevé connu, sur les mêmes échéances du rejeu :

| Horizon | Service / dernier relevé | Moyenne avec adapté / dernier relevé | Couverture du service | Couverture : moyenne avec adapté |
| ---: | ---: | ---: | ---: | ---: |
| 1 h | 0,982 | 0,977 | 76,5 % | 75,5 % |
| 3 h | 0,883 | 0,863 | 72,1 % | 69,7 % |
| 6 h | 0,759 | 0,732 | 72,4 % | 73,2 % |

Détail du rejeu pour la moyenne avec Chronos-2 adapté, erreurs en patients ou en points de pourcentage :

| Mesure | Hôpital | h | n | Erreur du service | Erreur de la moyenne | Écart, intervalle à 90 % | Verdict |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| Patients en attente | Chicoutimi | 1 | 325 | 2,39 | 2,37 | -0,02 [-0,06 ; +0,01] | égal |
| Patients en attente | Chicoutimi | 3 | 311 | 4,53 | 4,52 | -0,01 [-0,15 ; +0,09] | égal |
| Patients en attente | Chicoutimi | 6 | 307 | 5,84 | 5,83 | -0,01 [-0,28 ; +0,17] | égal |
| Patients en attente | La Baie | 1 | 325 | 1,40 | 1,37 | -0,03 [-0,06 ; -0,01] | mieux |
| Patients en attente | La Baie | 3 | 311 | 2,33 | 2,19 | -0,14 [-0,23 ; -0,08] | mieux |
| Patients en attente | La Baie | 6 | 307 | 2,77 | 2,46 | -0,31 [-0,48 ; -0,20] | mieux |
| Patients en attente | Jonquière | 1 | 325 | 1,61 | 1,58 | -0,03 [-0,06 ; +0,01] | égal |
| Patients en attente | Jonquière | 3 | 311 | 2,86 | 2,77 | -0,09 [-0,17 ; +0,02] | égal |
| Patients en attente | Jonquière | 6 | 307 | 3,68 | 3,50 | -0,18 [-0,35 ; -0,03] | mieux |
| Patients présents | Chicoutimi | 1 | 325 | 3,27 | 3,23 | -0,04 [-0,11 ; +0,03] | égal |
| Patients présents | Chicoutimi | 3 | 311 | 6,88 | 6,77 | -0,11 [-0,28 ; +0,10] | égal |
| Patients présents | Chicoutimi | 6 | 307 | 8,85 | 8,74 | -0,11 [-0,46 ; +0,27] | égal |
| Patients présents | La Baie | 1 | 325 | 1,88 | 1,90 | +0,02 [-0,00 ; +0,06] | égal |
| Patients présents | La Baie | 3 | 311 | 3,02 | 2,95 | -0,06 [-0,13 ; -0,00] | mieux |
| Patients présents | La Baie | 6 | 307 | 3,73 | 3,60 | -0,14 [-0,27 ; -0,01] | mieux |
| Patients présents | Jonquière | 1 | 325 | 2,01 | 1,99 | -0,02 [-0,05 ; +0,04] | égal |
| Patients présents | Jonquière | 3 | 311 | 3,70 | 3,56 | -0,14 [-0,23 ; -0,03] | mieux |
| Patients présents | Jonquière | 6 | 307 | 5,22 | 4,76 | -0,46 [-0,71 ; -0,23] | mieux |
| Occupation des civières | Chicoutimi | 1 | 384 | 4,27 | 4,26 | -0,02 [-0,08 ; +0,08] | égal |
| Occupation des civières | Chicoutimi | 3 | 382 | 8,42 | 8,22 | -0,20 [-0,34 ; +0,02] | égal |
| Occupation des civières | Chicoutimi | 6 | 379 | 11,05 | 10,92 | -0,13 [-0,49 ; +0,31] | égal |
| Occupation des civières | La Baie | 1 | 384 | 11,10 | 11,20 | +0,10 [-0,14 ; +0,32] | égal |
| Occupation des civières | La Baie | 3 | 382 | 18,16 | 18,18 | +0,02 [-0,51 ; +0,49] | égal |
| Occupation des civières | La Baie | 6 | 379 | 22,19 | 22,30 | +0,11 [-0,64 ; +0,86] | égal |
| Occupation des civières | Jonquière | 1 | 384 | 6,62 | 6,72 | +0,11 [+0,04 ; +0,22] | moins bien |
| Occupation des civières | Jonquière | 3 | 382 | 11,43 | 11,27 | -0,16 [-0,40 ; +0,19] | égal |
| Occupation des civières | Jonquière | 6 | 379 | 14,33 | 14,20 | -0,13 [-0,48 ; +0,49] | égal |

## 7. Intervalles

Un intervalle est juste si 80 % des relevés y tombent. Les intervalles de Chronos-2 sont élargis par hôpital et par horizon, avec une marge mesurée sur la seconde moitié de la validation, comme ceux du service. Au test, fenêtres complètes :

| Modèle | 1 h brut | 1 h calibré | 3 h brut | 3 h calibré | 6 h brut | 6 h calibré |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Service | non relevé | 79,8 % | non relevé | 77,7 % | non relevé | 77,6 % |
| Tel quel | 79,6 % | 81,1 % | 75,6 % | 77,4 % | 73,8 % | 77,5 % |
| Adapté | 77,7 % | 81,8 % | 77,5 % | 78,6 % | 77,1 % | 79,9 % |
| Moyenne avec adapté | 77,7 % | 81,2 % | 75,7 % | 78,4 % | 74,3 % | 77,6 % |

La marge rapproche Chronos-2 des 80 % visés. Sur les relevés reçus, la moyenne comme le service restent trop étroits : 70 à 77 %.

## 8. Décision

**L'adaptation est utile à Chronos-2, mais aucun candidat ne prend place en ombre.**

| Condition | Exigé | Adapté face à tel quel | Moyenne avec adapté face au service |
| --- | --- | --- | --- |
| Rapport en validation | 0,980 au plus | 0,967, oui | 0,991, **non** |
| Rapport au test | 0,980 au plus | 0,953, oui | 0,989, **non** |
| Plus de cas mieux que de cas moins bien au test | Oui | 20 contre 0, oui | 2 contre 1, oui |
| Rejeu : erreur plus basse, sans plus de moins bien que de mieux | Oui | 0,972, 11 contre 0, oui | 0,979, 8 contre 1, oui |

Il y a aussi un obstacle pratique : les poids de Chronos-2 pèsent 478 Mo et la machine en ligne n'a que 952 Mo de mémoire, déjà partagés entre la base, l'API et la collecte.

La question sera reposée si une machine plus grande héberge la plateforme, ou si les [bilans](../../../docs/VALIDATION_PROTOCOL.md#les-bilans) montrent que LightGBM seul ne suffit pas.

## 9. Contrôles

- **Références retrouvées.** LightGBM recalculé donne exactement les erreurs publiées le 12 décembre. Chronos-2 tel quel les retrouve à moins de 0,0000001 près. Le calcul s'arrête sinon.
- **Adaptateurs identifiés.** L'empreinte de chaque adaptateur est vérifiée avant usage, contre le relevé d'apprentissage.
- **Un défaut corrigé avant l'étude.** Après son apprentissage, Chronos-2 restait en mode apprentissage et répondait en partie au hasard. Un essai du rechargement l'a montré. Le modèle repasse maintenant en mode lecture et donne deux fois la même réponse.
- **Tests** : [`tests/test_adaptation.py`](../../../tests/test_adaptation.py), sur séries synthétiques, sans carte graphique ni base.

Les résultats portent `modified: true` à côté du commit : le dossier de résultats et des textes n'étaient pas encore enregistrés. Le calcul est celui du commit. Les deux relevés d'apprentissage ne citent pas de commit, car ils ont été lancés juste avant.

## 10. Limites

- **Pas d'hiver.** Les archives vont d'août à début décembre.
- **Une période de test déjà lue** par les études précédentes. Seul le rejeu apporte des jours nouveaux.
- **Seize jours de rejeu**, fêtes comprises, avec des heures voisines qui se ressemblent.
- **Un apprentissage peut-être trop court.** Deux des cinq apprentissages progressaient encore à la dernière étape permise.
- **Deux vitesses essayées**, une seule taille d'adaptateur, un seul contexte de 168 heures. Un autre réglage pourrait donner un autre résultat.
- Les cas ne sont pas indépendants : mêmes journées, hôpitaux voisins, mesures liées. Avec 27 comparaisons, une ou deux peuvent paraître favorables par hasard.

## 11. Reproduire

Il faut l'environnement et les poids décrits dans [`ml/deep`](../../../ml/deep/README.md), et une carte graphique. Compter 40 minutes pour les trois apprentissages sur les archives, puis deux à quatre minutes par mesure.

Apprendre les adaptateurs :

```powershell
data\tooling\ml-venv\Scripts\python.exe -m ml.evaluation.adaptation learn --archives boussole=CHEMIN\boussole.csv github=CHEMIN\github.csv --allow-real-data --out reports\backtest\adaptation_20261229
```

Comparer, une mesure à la fois (`patients_waiting`, `patients_present`, puis `occupancy_pct`) :

```powershell
data\tooling\ml-venv\Scripts\python.exe -m ml.evaluation.adaptation run --archives boussole=CHEMIN\boussole.csv github=CHEMIN\github.csv --metric patients_waiting --reference reports\backtest\apprentissage_classique_20261212 --neural reports\backtest\retrospectif_20261212 --allow-real-data --out reports\backtest\adaptation_20261229
```

Refaire l'exercice sur les relevés reçus (base locale démarrée) :

```powershell
data\tooling\ml-venv\Scripts\python.exe -m ml.evaluation.adaptation learn --until 2026-12-13T08:00:00+00:00 --archives boussole=CHEMIN\boussole.csv github=CHEMIN\github.csv --allow-real-data --out reports\backtest\adaptation_20261229
```

```powershell
data\tooling\ml-venv\Scripts\python.exe -m ml.evaluation.adaptation replay --archives boussole=CHEMIN\boussole.csv github=CHEMIN\github.csv --metric patients_waiting --start 2026-12-13T08:00:00+00:00 --end 2026-12-29T16:00:00+00:00 --allow-real-data --out reports\backtest\adaptation_20261229
```

Synthèse et décision :

```powershell
data\tooling\ml-venv\Scripts\python.exe -m ml.evaluation.adaptation summary --out reports\backtest\adaptation_20261229
```

Résultats complets : [archives, en attente](patients_waiting.json), [présents](patients_present.json), [occupation](occupancy_pct.json) ; [rejeu, en attente](rejeu_patients_waiting.json), [présents](rejeu_patients_present.json), [occupation](rejeu_occupancy_pct.json) ; [apprentissage sur les archives](adaptation_archives.json), [pour le rejeu](adaptation_rejeu.json) ; [synthèse](synthese.json).

Données : ministère de la Santé et des Services sociaux du Québec, CC BY 4.0, par deux [archives publiques qualifiées](../../data_audit/hopitaux/qualification.md). Modèle : Chronos-2, Apache 2.0, révision `29ec3766d36d`.
