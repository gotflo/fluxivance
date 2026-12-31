# Comparatif rétrospectif G6 : Chronos-2 et TimesFM 2.5 face aux méthodes simples

**12 décembre 2026.** Disponibilité **reconstruite** : ces résultats portent sur des archives historiques. Ils ne valident aucune prévision prospective et ne changent rien à la porte des prévisions, qui reste fermée jusqu'à la décision G1.

## Sommaire

1. [En bref](#1-en-bref)
2. [Données](#2-données)
3. [Protocole](#3-protocole)
4. [Résultats](#4-résultats)
5. [Intervalles à 80 %](#5-intervalles-à-80-)
6. [Ressources mesurées](#6-ressources-mesurées)
7. [Limites](#7-limites)
8. [Ce que ce comparatif permet de décider](#8-ce-que-ce-comparatif-permet-de-décider)
9. [Reproduire](#9-reproduire)

## 1. En bref

- Sur 45 combinaisons (3 mesures, 3 hôpitaux, 5 horizons), TimesFM 2.5 fait mieux que la meilleure méthode simple dans 34 cas, jeu égal dans 10 et moins bien dans 1. Chronos-2 : 31, 12 et 2.
- Patients en attente et patients présents, de 3 à 24 heures : les deux modèles réduisent l'erreur moyenne de 9 à 41 % par rapport au champion simple. Seule exception : à Chicoutimi, pour les présents à 6 et 12 heures, la méthode « même heure la semaine passée » fait jeu égal.
- À 1 heure, la dernière valeur connue reste difficile à battre : gain de 8 à 17 % à Chicoutimi et à La Baie, jeu égal à Jonquière.
- L'occupation des civières est la mesure la plus difficile. À La Baie, qui compte 7 civières, une personne de plus déplace le taux de 14 points ; à 1 heure, les deux modèles y font moins bien que la dernière valeur.
- TimesFM 2.5 a une erreur plus basse que Chronos-2 dans 42 cas sur 45, avec des écarts faibles.
- Calcul complet en moins d'une minute par mesure sur la RTX 4060 du poste, avec 1,3 Go de mémoire GPU pour les deux modèles chargés ensemble.

## 2. Données

| Archive | Période | Taille | SHA-256 (début) |
| --- | --- | ---: | --- |
| Boussole (`boussole_archive`) | 10 août au 4 novembre | 12 254 219 octets | `e63d96a438fb` |
| Miroir GitHub au commit `0761254e` (`github_archive`) | 2 septembre au 2 décembre | 33 966 365 octets | `ef1d703a332a` |

- Les deux archives ont été qualifiées le 3 décembre (données du MSSS, CC BY 4.0). Les fichiers relus sont les copies locales de l'audit ; leurs empreintes sont identiques à celles du [rapport de qualification](../../data_audit/qualification.md). Rien n'a été retéléchargé.
- Elles sont réunies heure par heure : 1 490 heures communes par hôpital, sans aucun conflit entre valeurs renseignées. Six lignes à l'heure locale ambiguë du 1er novembre (retour à l'heure normale) sont écartées.
- Chaque série couvre du 10 août à 18 h UTC au 2 décembre à 4 h UTC, soit 2 723 heures. Couverture : 97,7 % à Chicoutimi, 98,1 % à Jonquière et à La Baie. Les trous restent des trous, rien n'est imputé.

## 3. Protocole

- **Origines glissantes**, une par heure, avec un contexte de 168 heures. Horizons de 1, 3, 6, 12 et 24 heures ; les deux derniers restent expérimentaux selon V6.
- **Découpage temporel** 60/20/20 avec une purge de 24 heures aux frontières. Origines d'entraînement jusqu'au 16 octobre, de validation du 17 octobre au 8 novembre, de test du 9 novembre au 1er décembre.
- **Méthodes simples** : dernière valeur (`persistence-v1`), même heure la veille (`daily-naive-v1`), même heure la semaine passée (`weekly-naive-v1`), plus leurs intervalles conformes à 80 %, appris sur la seule validation.
- **Chronos-2 et TimesFM 2.5 en zéro-shot** : aucun entraînement, aucun réglage. Les révisions et les empreintes des poids sont vérifiées au chargement ([manifeste](../../../ml/deep/checkpoints.json)). Chronos-2 reçoit les heures manquantes sous forme de NaN. TimesFM 2.5 s'abstient dès que la fenêtre a un trou, pour éviter son interpolation interne.
- **Comparaison appariée** : seuls comptent les couples (origine, horizon) où tous les modèles ont prévu et où la valeur réelle est connue.
- **Champion simple** : pour chaque série et chaque horizon, la méthode simple qui a la plus faible erreur moyenne absolue (MAE) sur la validation. Le test ne sert jamais à ce choix. L'écart de MAE entre un modèle et ce champion porte un intervalle bootstrap à 90 %, par blocs de 24 heures. Le verdict « mieux » ou « moins bien » n'est donné que si cet intervalle exclut zéro ; sinon, c'est « égal ».

## 4. Résultats

Nombre de combinaisons (hôpital et horizon) par verdict :

| Mesure | Modèle | Mieux | Égal | Moins bien |
| --- | --- | ---: | ---: | ---: |
| Patients en attente | Chronos-2 | 14 | 1 | 0 |
| Patients en attente | TimesFM 2.5 | 14 | 1 | 0 |
| Patients présents | Chronos-2 | 12 | 3 | 0 |
| Patients présents | TimesFM 2.5 | 12 | 3 | 0 |
| Occupation des civières | Chronos-2 | 5 | 8 | 2 |
| Occupation des civières | TimesFM 2.5 | 8 | 6 | 1 |

Dans les tableaux suivants, les valeurs sont des MAE en patients, ou en points de pourcentage pour l'occupation. Le verdict entre parenthèses compare chaque modèle au champion simple de la même ligne.

### Patients en attente

| Hôpital | h | Champion simple | MAE champion | Chronos-2 | TimesFM 2.5 |
| --- | ---: | --- | ---: | ---: | ---: |
| Chicoutimi | 1 | dernière valeur | 2,92 | 2,45 (mieux) | 2,56 (mieux) |
| Chicoutimi | 3 | dernière valeur | 6,41 | 4,49 (mieux) | 4,38 (mieux) |
| Chicoutimi | 6 | veille | 10,82 | 6,46 (mieux) | 6,35 (mieux) |
| Chicoutimi | 12 | veille | 10,49 | 8,10 (mieux) | 7,20 (mieux) |
| Chicoutimi | 24 | veille | 10,17 | 8,44 (mieux) | 7,80 (mieux) |
| Jonquière | 1 | dernière valeur | 1,85 | 1,82 (égal) | 1,82 (égal) |
| Jonquière | 3 | dernière valeur | 3,67 | 3,33 (mieux) | 3,24 (mieux) |
| Jonquière | 6 | veille | 6,44 | 4,42 (mieux) | 4,38 (mieux) |
| Jonquière | 12 | veille | 6,29 | 4,97 (mieux) | 4,83 (mieux) |
| Jonquière | 24 | veille | 6,20 | 5,51 (mieux) | 5,39 (mieux) |
| La Baie | 1 | dernière valeur | 1,76 | 1,56 (mieux) | 1,56 (mieux) |
| La Baie | 3 | dernière valeur | 3,87 | 2,58 (mieux) | 2,56 (mieux) |
| La Baie | 6 | veille | 3,54 | 3,01 (mieux) | 3,01 (mieux) |
| La Baie | 12 | veille | 3,45 | 2,88 (mieux) | 2,80 (mieux) |
| La Baie | 24 | veille | 3,33 | 2,88 (mieux) | 2,84 (mieux) |

### Patients présents

| Hôpital | h | Champion simple | MAE champion | Chronos-2 | TimesFM 2.5 |
| --- | ---: | --- | ---: | ---: | ---: |
| Chicoutimi | 1 | dernière valeur | 3,49 | 2,92 (mieux) | 2,90 (mieux) |
| Chicoutimi | 3 | dernière valeur | 8,39 | 5,93 (mieux) | 5,72 (mieux) |
| Chicoutimi | 6 | semaine passée | 8,75 | 7,80 (égal) | 7,57 (égal) |
| Chicoutimi | 12 | semaine passée | 8,77 | 9,91 (égal) | 9,25 (égal) |
| Chicoutimi | 24 | veille | 12,27 | 10,17 (mieux) | 9,20 (mieux) |
| Jonquière | 1 | dernière valeur | 2,20 | 2,23 (égal) | 2,17 (égal) |
| Jonquière | 3 | dernière valeur | 4,34 | 3,83 (mieux) | 3,85 (mieux) |
| Jonquière | 6 | veille | 7,46 | 5,26 (mieux) | 5,19 (mieux) |
| Jonquière | 12 | veille | 7,21 | 5,76 (mieux) | 5,68 (mieux) |
| Jonquière | 24 | veille | 7,33 | 6,50 (mieux) | 6,24 (mieux) |
| La Baie | 1 | dernière valeur | 2,10 | 1,93 (mieux) | 1,84 (mieux) |
| La Baie | 3 | dernière valeur | 4,38 | 3,02 (mieux) | 2,90 (mieux) |
| La Baie | 6 | semaine passée | 4,61 | 3,51 (mieux) | 3,42 (mieux) |
| La Baie | 12 | semaine passée | 4,61 | 3,43 (mieux) | 3,40 (mieux) |
| La Baie | 24 | semaine passée | 4,80 | 3,66 (mieux) | 3,61 (mieux) |

### Occupation des civières

| Hôpital | h | Champion simple | MAE champion | Chronos-2 | TimesFM 2.5 |
| --- | ---: | --- | ---: | ---: | ---: |
| Chicoutimi | 1 | dernière valeur | 4,55 | 4,61 (égal) | 4,38 (égal) |
| Chicoutimi | 3 | dernière valeur | 9,64 | 9,24 (égal) | 8,37 (égal) |
| Chicoutimi | 6 | dernière valeur | 14,45 | 12,66 (égal) | 11,52 (égal) |
| Chicoutimi | 12 | veille | 17,45 | 15,60 (égal) | 14,56 (mieux) |
| Chicoutimi | 24 | veille | 17,46 | 15,15 (mieux) | 14,18 (mieux) |
| Jonquière | 1 | dernière valeur | 7,28 | 7,54 (moins bien) | 7,43 (égal) |
| Jonquière | 3 | dernière valeur | 14,00 | 13,69 (égal) | 13,30 (mieux) |
| Jonquière | 6 | dernière valeur | 18,88 | 17,10 (mieux) | 16,49 (mieux) |
| Jonquière | 12 | dernière valeur | 21,36 | 19,37 (mieux) | 18,08 (mieux) |
| Jonquière | 24 | semaine passée | 21,24 | 20,41 (égal) | 19,60 (égal) |
| La Baie | 1 | dernière valeur | 11,09 | 12,34 (moins bien) | 12,12 (moins bien) |
| La Baie | 3 | dernière valeur | 20,74 | 20,64 (égal) | 20,25 (égal) |
| La Baie | 6 | dernière valeur | 25,77 | 24,19 (égal) | 23,44 (mieux) |
| La Baie | 12 | dernière valeur | 32,17 | 27,34 (mieux) | 26,06 (mieux) |
| La Baie | 24 | semaine passée | 34,90 | 27,08 (mieux) | 25,73 (mieux) |

Les rapports produits par la commande donnent, pour chaque série, toutes les mesures (MAE, RMSE, biais, pinball, couverture, MAE relative à la dernière valeur) et les abstentions : [patients en attente](patients_waiting/backtest.md), [patients présents](patients_present/backtest.md), [occupation](occupancy_pct/backtest.md). Les fichiers `backtest.json` voisins contiennent les mêmes chiffres non arrondis.

## 5. Intervalles à 80 %

Part des valeurs réelles comprises entre q10 et q90, en moyenne sur les neuf séries :

| Modèle | 1 h | 3 h | 6 h | 12 h | 24 h | Plage par série |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| TimesFM 2.5 | 84,3 % | 78,0 % | 77,4 % | 80,6 % | 81,1 % | 68,4 à 92,7 % |
| Chronos-2 | 79,6 % | 75,6 % | 73,8 % | 76,0 % | 78,2 % | 64,4 à 85,3 % |
| Dernière valeur et intervalle conforme | 83,5 % | 79,3 % | 78,4 % | 78,2 % | 78,5 % | 63,3 à 89,8 % |
| Semaine passée et intervalle conforme | 79,7 % | 79,5 % | 79,4 % | 79,2 % | 78,7 % | 75,1 à 84,7 % |

Les intervalles de TimesFM 2.5 sont les mieux centrés sur 80 % en moyenne. Ceux de Chronos-2 sont un peu trop étroits. Aucun modèle n'a été recalibré : une calibration hors test reste à faire (F17). Le pinball des méthodes ponctuelles ne compte que la médiane ; il ne se compare qu'entre modèles qui donnent des intervalles.

## 6. Ressources mesurées

Poste Windows 11, RTX 4060 Laptop (8 Go), PyTorch 2.11.0 avec CUDA 12.8. Chiffres de la mesure des patients en attente ; les deux autres sont du même ordre.

| Modèle | Chargement | Poids en mémoire GPU | Pic de calcul en plus | Temps par fenêtre, en lots |
| --- | ---: | ---: | ---: | ---: |
| Chronos-2 | 6,6 s | 456 Mo | 185 Mo | 0,9 ms |
| TimesFM 2.5 | 3,1 s | 882 Mo | 72 Mo | 3,8 ms |

Chaque mesure demande 7 420 fenêtres par modèle (trois hôpitaux, cinq horizons). Le processus monte à 2,5 Go de mémoire vive. Le temps d'un appel isolé, comme en production, n'a pas été mesuré de façon systématique. TimesFM 2.5 traite désormais les fenêtres par lots de 32 : avec la valeur par défaut (1), il prenait 128 ms par fenêtre, et les sorties des deux réglages diffèrent au plus de 0,000008.

## 7. Limites

- **Rétrospectif.** L'heure de première diffusion des valeurs historiques est inconnue : la disponibilité est reconstruite, pas observée.
- **Une seule période de test**, 23 jours en novembre. Rien ne dit comment les modèles se comportent en hiver ou pendant une vague de grippe.
- **Échantillon réduit à Chicoutimi.** La règle de TimesFM 2.5 (fenêtre de 168 heures sans trou) y ramène l'échantillon apparié à 177 couples par horizon, contre 374 à 376 ailleurs. Les autres modèles sont jugés sur ces mêmes couples.
- **Un verdict fragile.** Les intervalles de ce rapport viennent de 500 tirages. Refait le 30 décembre avec les 2 000 tirages utilisés depuis, le comparatif garde 89 verdicts sur 90. Le dernier change : pour l'occupation à 12 heures à Chicoutimi, TimesFM 2.5 passe de « mieux » à « égal », soit 33 cas mieux au lieu de 34.
- **Trois hôpitaux** d'une seule région.
- **Pas de modèle d'apprentissage classique dans ce comparatif.** Ce volet a été traité ensuite, sur les mêmes couples : [LightGBM](../apprentissage_classique_20261212/README.md). LoRA n'a pas été tenté.
- **Pas en ligne.** La VM Micro (1 Go de mémoire) ne peut pas faire tourner ces modèles. Une exécution en ligne attend la VM Ampere ; d'ici là, seul le poste peut les servir.

## 8. Ce que ce comparatif permet de décider

- **Recommandation** : TimesFM 2.5 comme premier challenger et Chronos-2 en second, tous deux en mode ombre (shadow) dès que la porte G1 sera ouverte et qu'une machine pourra les servir. Les méthodes simples restent le champion officiel jusqu'à une validation prospective sur les mêmes origines.
- **Rien n'a été promu.** Aucune prévision n'a été inscrite dans le registre et la configuration des prévisions n'a pas changé.
- **Pour l'occupation à 1 heure**, la dernière valeur reste la référence à battre, notamment dans les petites urgences.

## 9. Reproduire

Environnement séparé de celui du collecteur, versions verrouillées dans [`ml/deep/requirements.txt`](../../../ml/deep/requirements.txt) :

```powershell
data\tooling\uv\bin\uv.exe venv data\tooling\ml-venv --python data\tooling\python\cpython-3.12-windows-x86_64-none\python.exe
data\tooling\uv\bin\uv.exe pip install --python data\tooling\ml-venv\Scripts\python.exe -r ml\deep\requirements.txt
```

Poids aux révisions du manifeste (environ 1,4 Go), vérifiés au chargement :

```powershell
python -m scripts.fetch_checkpoints
```

Comparatif, une mesure à la fois (`patients_waiting`, `patients_present` ou `occupancy_pct`) :

```powershell
data\tooling\ml-venv\Scripts\python.exe -m ml.evaluation.run_backtest --archives boussole=CHEMIN\boussole.csv github=CHEMIN\github.csv --metric patients_waiting --horizons 1,3,6,12,24 --models chronos2,timesfm25 --device cuda --allow-real-data --out reports\backtest\retrospectif_20261212\patients_waiting
```

L'option `--allow-real-data` rend explicite la décision, prise le 12 décembre 2026, de lancer ce calcul sur les archives réelles.
