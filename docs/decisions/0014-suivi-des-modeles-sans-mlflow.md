# ADR 0014 : suivre les modèles sans MLflow

Proposition du 29 décembre 2026, décision du 2 janvier 2027 prise par le responsable du projet. **Statut : acceptée.** Elle s'écarte du cahier des charges, qui cite MLflow. Aucun coût ni droit n'est modifié.

## Contexte

Le [cahier des charges](../CAHIER_DES_CHARGES.md#moteur-de-prévision) demande d'enregistrer, pour chaque modèle, de quoi le refaire et revenir en arrière, et il nomme MLflow pour cela. MLflow n'a jamais été installé. Ce qu'il devait garder l'est déjà autrement :

| Demandé | Où c'est gardé |
| --- | --- |
| Révision et empreinte des poids téléchargés | [`ml/deep/checkpoints.json`](../../ml/deep/checkpoints.json), recopiées dans l'étude d'adaptation |
| Empreinte des données | Manifeste du paquet LightGBM et rapports d'étude |
| Commit du code | Manifeste du paquet : un arbre de travail modifié est refusé en service |
| Versions des bibliothèques, réglages | Manifeste du paquet, relevé d'apprentissage de l'adaptateur |
| Calibrateur | Marge de chaque modèle, dans le manifeste et dans les rapports |
| Version utilisée par chaque prévision | Table `model_registry`, en ajout seulement |
| Retour en arrière | Les anciens paquets sont conservés, la copie d'un paquet est une commande |

## Décision

1. Garder ces manifestes et la table `model_registry` comme seul suivi des modèles.
2. Ne pas installer MLflow : il ajouterait un service à tenir à jour et une seconde version des mêmes faits. La machine en ligne n'a que 1 Go de mémoire.
3. Garder les mêmes exigences : un modèle sans empreinte, sans commit ou sans données identifiées n'entre pas en service.

## Ce que l'on perd

L'écran de MLflow, qui compare des dizaines d'essais d'un coup d'œil. Avec un apprentissage par semaine et quelques études, les rapports de [`reports/backtest`](../../reports/backtest) suffisent.

## Quand y revenir

Si plusieurs personnes apprennent des modèles en même temps, ou si les essais deviennent trop nombreux pour être lus dans des rapports.
