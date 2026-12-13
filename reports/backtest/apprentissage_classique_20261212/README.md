# Modèle d'apprentissage classique G6 : LightGBM face aux méthodes simples et aux modèles neuronaux

**12 décembre 2026.** Disponibilité **reconstruite** : ces résultats portent sur des archives historiques. Ils ne valident aucune prévision prospective et ne changent rien à la porte des prévisions, qui reste fermée jusqu'à la décision G1.

## Sommaire

1. [En bref](#1-en-bref)
2. [Le modèle](#2-le-modèle)
3. [Protocole](#3-protocole)
4. [Résultats](#4-résultats)
5. [Intervalles à 80 %](#5-intervalles-à-80-)
6. [Mise à l'épreuve indépendante](#6-mise-à-lépreuve-indépendante)
7. [Ressources mesurées](#7-ressources-mesurées)
8. [Limites](#8-limites)
9. [Ce que ce comparatif permet de décider](#9-ce-que-ce-comparatif-permet-de-décider)
10. [Reproduire](#10-reproduire)

## 1. En bref

- Sur les 45 combinaisons (3 mesures, 3 hôpitaux, 5 horizons) et sur les mêmes couples que le [comparatif neuronal](../retrospectif_20261212/README.md), LightGBM fait mieux que la meilleure méthode simple dans 37 cas, jeu égal dans 8 et moins bien dans aucun. TimesFM 2.5 : 34, 10 et 1. Chronos-2 : 31, 12 et 2.
- Sur toutes les origines de test, sans la règle de fenêtre complète de TimesFM : 35 mieux, 10 égal, 0 moins bien.
- Son erreur moyenne vaut 0,80 fois celle du champion simple (moyenne géométrique sur les 45 combinaisons), contre 0,82 pour TimesFM 2.5 et 0,85 pour Chronos-2. Elle est plus basse que celle de TimesFM 2.5 dans 30 cas sur 45 et que celle de Chronos-2 dans 41. Ces écarts entre modèles ne sont pas testés origine par origine (section 8).
- Point faible : quand le niveau monte d'une période à l'autre, il sous-estime. À Jonquière, l'occupation à 24 heures est sous-estimée de 10,9 points en moyenne sur le test.
- Ses intervalles q10-q90 sont calibrés sur la validation : couverture de 78 à 80 % selon l'horizon au test, contre 67 à 77 % sans calibration.
- Un modèle complet par mesure s'apprend en 8 à 15 secondes sur le processeur du poste, avec moins de 100 Mo de mémoire. Une prévision coûte moins d'une milliseconde. Son processus de prévision (78 Mo mesurés sur le poste) tient dans la mémoire disponible de la VM Micro (558 Mo), ce que les modèles neuronaux ne permettent pas ; il n'y a pas encore été essayé.

## 2. Le modèle

- **LightGBM 4.7.0 en régression quantile directe**, comme le prévoit V6 (« ETS, LightGBM/XGBoost »). Pour chaque série et chaque horizon, trois modèles prévoient q10, q50 et q90. La médiane sert de prévision ponctuelle.
- **Cible** : l'écart entre la valeur à l'horizon et la dernière valeur connue, plutôt que le niveau. Les arbres ne savent pas prolonger un niveau jamais vu ; l'écart y échappe en partie.
- **Variables**, toutes connues à l'origine : dernière valeur, retards de 1, 2, 3, 6 et 12 heures, valeur de la même heure que la cible la veille et la semaine passée, moyennes sur 3, 6, 24 et 168 heures, écart-type, minimum et maximum sur 24 heures, nombre d'heures manquantes, heure et jour de la cible et de l'origine à l'heure de Toronto. Une heure qui tomberait après l'origine reste vide : aucune valeur future ne peut entrer.
- **Trous** : un trou reste vide ; LightGBM sait apprendre avec des valeurs absentes. Le modèle prévoit dès que l'origine est observée.
- **Sorties** : les trois quantiles sont remis dans l'ordre, puis ramenés à zéro s'ils sont négatifs. Une occupation supérieure à 100 % reste permise.
- Code : [`ml/classical/boosting.py`](../../../ml/classical/boosting.py). Réglages fixés avant tout calcul sur données réelles et inchangés depuis : 15 feuilles, taux d'apprentissage 0,05, au moins 20 lignes par feuille, graine fixe, calcul déterministe.

## 3. Protocole

Mêmes archives (Boussole et miroir GitHub, réunies heure par heure), mêmes séries, même découpage et mêmes origines de test que le [comparatif du 12 décembre](../retrospectif_20261212/README.md#3-protocole) : origines d'entraînement jusqu'au 16 octobre, de validation du 17 octobre au 8 novembre, de test du 9 novembre au 1er décembre. Le test n'est jamais lu pour apprendre, régler ou calibrer.

| Étape | Données | Rôle |
| --- | --- | --- |
| 1 | Entraînement | Apprentissage des trois quantiles |
| 1 | Première moitié de la validation | Arrêt anticipé : nombre d'itérations de chaque modèle |
| 2 | Seconde moitié de la validation | Erreur de validation et marge de calibration des intervalles, sur des données que l'étape 1 n'a pas vues |
| 3 | Entraînement et toute la validation | Réapprentissage avec les itérations retenues, puis prévision du test avec la marge de l'étape 2 |

- **Calibration des intervalles** (calibration conforme des quantiles, CQR) : sur la seconde moitié de la validation, l'écart de chaque valeur réelle à l'intervalle q10-q90 est mesuré ; la marge retenue est l'écart de rang ceil(0,8 (n + 1)). Elle élargit l'intervalle s'il est trop étroit, le resserre s'il est trop large. La médiane ne bouge pas.
- **Champion simple et verdicts** : comme le 12 décembre, le champion de chaque horizon est la méthode simple de plus faible MAE sur la validation, et le verdict « mieux » ou « moins bien » n'est donné que si l'intervalle bootstrap à 90 % de l'écart de MAE, par blocs de 24 heures, exclut zéro. L'intervalle est désormais estimé avec 2 000 tirages au lieu de 500, pour qu'un verdict proche de la limite ne dépende pas du hasard du tirage. Les 90 verdicts de LightGBM (deux modes, 45 combinaisons chacun) sont identiques avec 500 tirages.
- **Mêmes couples que les modèles neuronaux** : leurs poids ne sont plus sur le poste. L'option `--complete-windows` limite le test aux origines dont la fenêtre de 168 heures est complète, ce qui est exactement la règle d'abstention de TimesFM 2.5. Contrôle : pour les 45 combinaisons, le champion, le nombre de couples et la MAE du champion sont identiques, au centième près et au-delà, à ceux du comparatif du 12 décembre.

## 4. Résultats

| Mesure | Mêmes couples que les modèles neuronaux | Toutes les origines de test |
| --- | --- | --- |
| Patients en attente | 14 mieux, 1 égal, 0 moins bien | 13 mieux, 2 égal, 0 moins bien |
| Patients présents | 12 mieux, 3 égal, 0 moins bien | 11 mieux, 4 égal, 0 moins bien |
| Occupation des civières | 11 mieux, 4 égal, 0 moins bien | 11 mieux, 4 égal, 0 moins bien |
| **Total** | **37 mieux, 8 égal, 0 moins bien** | **35 mieux, 10 égal, 0 moins bien** |

Valeurs ci-dessous : MAE sur les mêmes couples, en patients ou en points de pourcentage pour l'occupation. Les colonnes Chronos-2 et TimesFM 2.5 reprennent le comparatif du 12 décembre. Le verdict entre parenthèses compare LightGBM au champion simple de la ligne.

### Patients en attente

| Hôpital | h | Champion simple | MAE champion | Chronos-2 | TimesFM 2.5 | LightGBM |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Chicoutimi | 1 | dernière valeur | 2,92 | 2,45 | 2,56 | 2,40 (mieux) |
| Chicoutimi | 3 | dernière valeur | 6,41 | 4,49 | 4,38 | 3,95 (mieux) |
| Chicoutimi | 6 | veille | 10,82 | 6,46 | 6,35 | 5,59 (mieux) |
| Chicoutimi | 12 | veille | 10,49 | 8,10 | 7,20 | 7,05 (mieux) |
| Chicoutimi | 24 | veille | 10,17 | 8,44 | 7,80 | 7,26 (mieux) |
| Jonquière | 1 | dernière valeur | 1,85 | 1,82 | 1,82 | 1,73 (mieux) |
| Jonquière | 3 | dernière valeur | 3,67 | 3,33 | 3,24 | 3,09 (mieux) |
| Jonquière | 6 | veille | 6,44 | 4,42 | 4,38 | 4,09 (mieux) |
| Jonquière | 12 | veille | 6,29 | 4,97 | 4,83 | 4,93 (mieux) |
| Jonquière | 24 | veille | 6,20 | 5,51 | 5,39 | 4,89 (mieux) |
| La Baie | 1 | dernière valeur | 1,76 | 1,56 | 1,56 | 1,49 (mieux) |
| La Baie | 3 | dernière valeur | 3,87 | 2,58 | 2,56 | 2,43 (mieux) |
| La Baie | 6 | veille | 3,54 | 3,01 | 3,01 | 2,88 (mieux) |
| La Baie | 12 | veille | 3,45 | 2,88 | 2,80 | 3,08 (égal) |
| La Baie | 24 | veille | 3,33 | 2,88 | 2,84 | 2,87 (mieux) |

### Patients présents

| Hôpital | h | Champion simple | MAE champion | Chronos-2 | TimesFM 2.5 | LightGBM |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Chicoutimi | 1 | dernière valeur | 3,49 | 2,92 | 2,90 | 2,86 (mieux) |
| Chicoutimi | 3 | dernière valeur | 8,39 | 5,93 | 5,72 | 5,50 (mieux) |
| Chicoutimi | 6 | semaine passée | 8,75 | 7,80 | 7,57 | 6,91 (mieux) |
| Chicoutimi | 12 | semaine passée | 8,77 | 9,91 | 9,25 | 7,95 (égal) |
| Chicoutimi | 24 | veille | 12,27 | 10,17 | 9,20 | 9,52 (mieux) |
| Jonquière | 1 | dernière valeur | 2,20 | 2,23 | 2,17 | 2,12 (mieux) |
| Jonquière | 3 | dernière valeur | 4,34 | 3,83 | 3,85 | 3,80 (mieux) |
| Jonquière | 6 | veille | 7,46 | 5,26 | 5,19 | 5,21 (mieux) |
| Jonquière | 12 | veille | 7,21 | 5,76 | 5,68 | 6,74 (égal) |
| Jonquière | 24 | veille | 7,33 | 6,50 | 6,24 | 6,41 (égal) |
| La Baie | 1 | dernière valeur | 2,10 | 1,93 | 1,84 | 1,88 (mieux) |
| La Baie | 3 | dernière valeur | 4,38 | 3,02 | 2,90 | 2,94 (mieux) |
| La Baie | 6 | semaine passée | 4,61 | 3,51 | 3,42 | 3,38 (mieux) |
| La Baie | 12 | semaine passée | 4,61 | 3,43 | 3,40 | 3,42 (mieux) |
| La Baie | 24 | semaine passée | 4,80 | 3,66 | 3,61 | 3,76 (mieux) |

### Occupation des civières

| Hôpital | h | Champion simple | MAE champion | Chronos-2 | TimesFM 2.5 | LightGBM |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Chicoutimi | 1 | dernière valeur | 4,55 | 4,61 | 4,38 | 4,39 (mieux) |
| Chicoutimi | 3 | dernière valeur | 9,64 | 9,24 | 8,37 | 8,29 (mieux) |
| Chicoutimi | 6 | dernière valeur | 14,45 | 12,66 | 11,52 | 11,22 (mieux) |
| Chicoutimi | 12 | veille | 17,45 | 15,60 | 14,56 | 15,55 (égal) |
| Chicoutimi | 24 | veille | 17,46 | 15,15 | 14,18 | 13,31 (mieux) |
| Jonquière | 1 | dernière valeur | 7,28 | 7,54 | 7,43 | 7,27 (égal) |
| Jonquière | 3 | dernière valeur | 14,00 | 13,69 | 13,30 | 13,06 (mieux) |
| Jonquière | 6 | dernière valeur | 18,88 | 17,10 | 16,49 | 16,07 (mieux) |
| Jonquière | 12 | dernière valeur | 21,36 | 19,37 | 18,08 | 19,14 (mieux) |
| Jonquière | 24 | semaine passée | 21,24 | 20,41 | 19,60 | 21,04 (égal) |
| La Baie | 1 | dernière valeur | 11,09 | 12,34 | 12,12 | 11,09 (égal) |
| La Baie | 3 | dernière valeur | 20,74 | 20,64 | 20,25 | 18,87 (mieux) |
| La Baie | 6 | dernière valeur | 25,77 | 24,19 | 23,44 | 21,68 (mieux) |
| La Baie | 12 | dernière valeur | 32,17 | 27,34 | 26,06 | 22,53 (mieux) |
| La Baie | 24 | semaine passée | 34,90 | 27,08 | 25,73 | 24,08 (mieux) |


LightGBM fait mieux que TimesFM 2.5 surtout de 1 à 6 heures, sur les patients en attente et sur l'occupation à La Baie. TimesFM 2.5 reste devant sur plusieurs horizons de 12 et 24 heures, en particulier à Jonquière (section 8). Les rapports complets, avec toutes les mesures et les abstentions, sont dans les dossiers [`fenetres_completes`](fenetres_completes/) (mêmes couples que les modèles neuronaux) et [`toutes_origines`](toutes_origines/).

## 5. Intervalles à 80 %

Part des valeurs réelles comprises entre q10 et q90, en moyenne sur les neuf séries, mêmes couples que les modèles neuronaux :

| Modèle | 1 h | 3 h | 6 h | 12 h | 24 h |
| --- | ---: | ---: | ---: | ---: | ---: |
| LightGBM calibré | 79,8 % | 77,7 % | 77,6 % | 78,6 % | 78,6 % |
| LightGBM sans calibration | 77,1 % | 71,8 % | 69,0 % | 67,0 % | 69,7 % |
| TimesFM 2.5 (12 décembre) | 84,3 % | 78,0 % | 77,4 % | 80,6 % | 81,1 % |

- Sans calibration, les quantiles appris étaient trop serrés : 70,9 % en moyenne. La calibration sur la seconde moitié de la validation ramène la moyenne à 78,5 %, avec une plage de 65,5 à 86,6 % selon la série et l'horizon.
- Les intervalles restent plus étroits que ceux de la dernière valeur avec intervalle conforme : de 0,64 à 0,93 fois leur largeur selon l'horizon.
- La couverture reste un peu sous 80 % : le niveau monte pendant le test, et un intervalle appris sur le passé ne le suit pas entièrement.

## 6. Mise à l'épreuve indépendante

Un relecteur indépendant a examiné le code et refait les calculs dans un dossier séparé, sans modifier le dépôt, avec une seule consigne de méthode : ne jamais choisir ou régler quoi que ce soit en regardant le test.

**Confirmé**

- Aucune fuite.
  - Valeurs futures perturbées après trois coupures : 5 sur 5, 755 sur 755 et 1 990 sur 1 990 prévisions identiques.
  - Témoin : changer une seule valeur de validation modifie 2 475 prévisions.
- Aucun faux gain sur 42 marches aléatoires : aucun verdict « mieux » n'y est donné à tort.
- Calcul déterministe d'une exécution à l'autre.
- Verdicts stables quand les blocs du bootstrap passent de 24 à 48 puis 72 heures : 37, 37 et 36 « mieux ».
- Changement d'heure correct. Une série constante est prévue exactement. Une occupation supérieure à 100 % est conservée.
- Après les corrections ci-dessous, ses contrôles ont été relancés sur la version finale : 20 réussis. La seule alerte est un gain de 12 % à 24 heures sur une marche aléatoire, dû au hasard, que le bootstrap classe bien « égal ».

**Corrigé à la suite de l'examen**

| Constat | Correction |
| --- | --- |
| Intervalles trop étroits (70,9 % au lieu de 80 %) | Calibration conforme sur la seconde moitié de la validation |
| Erreur de validation affichée optimiste : les itérations étaient choisies sur ces mêmes données | Arrêt anticipé et mesure sur deux moitiés distinctes de la validation |
| Arrêt du calcul quand le modèle s'abstient sur un horizon (historique trop court, panne couvrant la validation) | L'abstention est comptée comme pour les autres modèles |
| Aucun garde-fou si un autre appel utilisait une purge plus courte que l'horizon | Refus explicite de ce découpage |
| La prévision occupait tous les fils du processeur | Un seul fil, comme l'apprentissage ; consigne `OMP_NUM_THREADS=1` pour le service |
| Contextes de 24 ou 72 heures et horizons au-delà de 24 heures : aucun score, sans message (défaut antérieur à LightGBM) | Appariement horizon par horizon, entre les méthodes qui peuvent y répondre |
| Un verdict pouvait dépendre du tirage bootstrap | 2 000 tirages pour les verdicts |

**Variantes essayées sur la validation seule.** Rapport de MAE à la configuration retenue, sur la seconde moitié de la validation (moins de 1 : mieux) :

| Variante | MAE | Combinaisons améliorées sur 45 |
| --- | ---: | ---: |
| Autres graines aléatoires (mesure du bruit) | 0,993 à 0,997 | 26 à 29 |
| Un modèle commun aux trois hôpitaux | 0,982 | 32 |
| Cible en niveau au lieu de l'écart | 1,042 | 15 |
| Sans variables de calendrier | 1,063 | 4 |
| Retards de 48 et 72 heures en plus | 1,001 | 16 |
| Variables relatives à la dernière valeur | 0,999 | 25 |
| 7 feuilles au lieu de 15 | 0,996 | 25 |
| Taux d'apprentissage 0,02 | 0,993 | 32 |

Aucune variante ne fait nettement mieux que le bruit des graines. Le modèle commun aux trois hôpitaux est la piste la plus sérieuse, mais il perd 4 % sur l'occupation à Chicoutimi : il faudra le revoir sur une autre période avant de l'adopter. Deux choix sont confirmés : la cible en écart et les variables de calendrier.

## 7. Ressources mesurées

Poste Windows 11, processeur i7-13620H, un seul fil de calcul.

| Élément | Mesure |
| --- | --- |
| Apprentissage d'une mesure (3 hôpitaux, 5 horizons, 3 quantiles) | 7,6 s (occupation) à 15,1 s (présents) |
| Commande complète, lecture des archives comprise | 12 à 21 s par mesure |
| Mémoire du processus d'apprentissage (patients en attente) | 81 Mo au plus |
| Processus de prévision (chargement des 15 modèles d'un hôpital) | 78 Mo au plus |
| Première prévision des 5 horizons dans un processus neuf | 5,8 ms |
| Prévision d'une fenêtre pour 5 horizons, en régime établi | 0,85 à 0,98 ms |
| Taille des 135 modèles, en texte | 26,5 Mo |
| Paquets installés (lightgbm, numpy, scipy) | 4, 43 et 107 Mo sous Windows |

- Itérations retenues : médiane 76, de 1 à 1 996. Un seul des 135 modèles s'arrête à la première itération, ce qui revient à un quantile presque constant.
- **VM Micro** : 558 Mo de mémoire disponible le 13 décembre à 1 h 50 UTC, collecte et site compris. La prévision y tient avec une marge large. L'apprentissage n'y a pas été mesuré : il est prudent de l'exécuter sur le poste et d'envoyer les modèles.

## 8. Limites

- **Dérive du niveau.** Le niveau monte d'une période à l'autre ; à Jonquière, l'occupation moyenne passe de 70 % à l'entraînement à 90 % au test. Le modèle, appris sur le passé et figé pendant les 23 jours du test, sous-estime : biais moyen de -10,9 points sur l'occupation à 24 heures et de -4,6 patients présents à 12 heures à Jonquière. TimesFM 2.5, qui ne lit que la fenêtre récente, y est moins biaisé. En service, le modèle devra être réappris chaque semaine.
- **Pas de test apparié entre modèles.** Les prévisions des modèles neuronaux n'ont été gardées qu'en moyenne. « LightGBM plus bas que TimesFM 2.5 dans 30 cas sur 45 » compare des MAE sur les mêmes couples, sans intervalle de confiance sur leur écart. Pour trancher entre eux, il faudra conserver les prévisions origine par origine lors d'un prochain passage des modèles neuronaux.
- **Calibration approchée.** La marge est apprise avec les modèles de l'étape 1, puis appliquée aux modèles réappris sur toute la validation. La couverture mesurée au test (78 à 80 %) montre que l'approximation tient, sans garantie formelle.
- **Une seule période de test**, 23 jours en novembre, trois hôpitaux d'une région. Aucun jour férié n'est pris en compte : aucune source de calendrier n'a été qualifiée.
- **Rétrospectif.** L'heure de première diffusion des valeurs historiques est inconnue.

## 9. Ce que ce comparatif permet de décider

- **Recommandation** : ajouter LightGBM aux challengers en mode ombre dès l'ouverture de la porte G1, à côté de TimesFM 2.5 et de Chronos-2. C'est le seul des trois dont la prévision tient dans la mémoire de la VM Micro, avec un réapprentissage hebdomadaire fait sur le poste. Un essai sur la VM reste à faire.
- Les méthodes simples restent le champion officiel jusqu'à une validation prospective sur les mêmes origines.
- **Rien n'a été promu.** Aucune prévision n'a été inscrite dans le registre et la configuration des prévisions n'a pas changé.

## 10. Reproduire

Dépendances verrouillées dans [`ml/classical/requirements.txt`](../../../ml/classical/requirements.txt), sans carte graphique :

```powershell
data\tooling\uv\bin\uv.exe pip install --python .venv\Scripts\python.exe -r ml\classical\requirements.txt
```

Une mesure à la fois (`patients_waiting`, `patients_present` ou `occupancy_pct`) ; ajouter `--complete-windows` pour les couples du comparatif neuronal :

```powershell
$env:OMP_NUM_THREADS = "1"
.venv\Scripts\python.exe -m ml.evaluation.run_backtest --archives boussole=CHEMIN\boussole.csv github=CHEMIN\github.csv --metric patients_waiting --horizons 1,3,6,12,24 --models lightgbm --allow-real-data --out reports\backtest\apprentissage_classique_20261212\toutes_origines\patients_waiting
```

L'option `--allow-real-data` matérialise la décision du titulaire, donnée le 12 décembre 2026, de lancer les comparatifs G6 sur les archives réelles.
