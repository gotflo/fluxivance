# Protocole de validation

Comment on sait si une prévision valait quelque chose.

## Le principe

Une prévision est écrite et datée avant l'heure visée, puis comparée au relevé que le ministère publie ensuite. Entre les deux, personne ne peut la modifier : la base refuse.

| Étape | Règle |
| --- | --- |
| 1. Émission | Le modèle, les entrées, l'heure de coupure, l'heure d'émission et l'heure visée sont inscrits avec une empreinte SHA-256. L'heure visée est toujours dans le futur |
| 2. Attente | Rien ne change. Une nouvelle version du modèle fait une nouvelle prévision |
| 3. Rapprochement | Le relevé retenu est le plus proche de l'heure visée, à 10 minutes près. Il doit avoir été publié après l'émission. Un relevé ne sert qu'à une seule heure visée |
| 4. Évaluation | Erreur, erreur absolue, erreur au carré, et présence ou non dans l'intervalle |
| 5. Correction | Si le ministère corrige une valeur, une nouvelle évaluation s'ajoute. L'ancienne reste |

## Les états d'une vérification

| État | Sens |
| --- | --- |
| `pending` | L'heure visée est passée, on attend encore le relevé |
| `verified` | Relevé trouvé, erreur calculée |
| `missing` | Aucun relevé 24 heures après l'échéance |
| `invalid` | Relevé trouvé, mais sans valeur utilisable |
| `conflict` | Deux relevés à égale distance, ou relevé déjà attribué à une autre heure |

Une abstention est inscrite au registre avec son motif. Elle n'entre pas dans les erreurs, mais elle est comptée et publiée.

## Vérifier soi-même

- Chaque prévision a sa fiche de preuve : entrées, heures, empreintes, relevé reçu. Le navigateur y recalcule l'erreur.
- L'API donne la même fiche : `/api/v1/forecasts/{id}/proof`.
- [`scripts/reconstruct_forecasts.py`](../scripts/reconstruct_forecasts.py) refait toutes les prévisions depuis les fichiers bruts et compare valeurs et empreintes. Le 23 décembre 2026 : 7 128 prévisions et 11 808 évaluations identiques.

## Les bilans

Trois bilans jugent LightGBM face aux modèles simples, 30, 60 et 90 jours après la première émission du 20 décembre 2026. Ils seront définitifs les **20 janvier, 19 février et 21 mars 2027**.

La règle a été écrite avant de voir les résultats ([ADR 0011](decisions/0011-regle-des-bilans.md)). Un gain est démontré seulement si trois conditions sont réunies :

1. l'intervalle de l'écart d'erreur est tout entier favorable ;
2. au moins 240 échéances sont communes aux deux modèles ;
3. entre 70 et 90 % des relevés tombent dans l'intervalle annoncé à 80 %.

À part, on vérifie que 95 % des prévisions éligibles ont trouvé leur relevé.

```powershell
.\.venv\Scripts\python.exe -m ml.evaluation.prospective --help
```

## Limites

- La référence est le relevé public du ministère, pas une mesure indépendante au chevet.
- Les échéances voisines se ressemblent : 1 000 prévisions ne valent pas 1 000 expériences séparées. D'où le calcul par blocs de 24.
- Avec 27 comparaisons, une ou deux peuvent paraître favorables par hasard.
- Quelques semaines d'hiver ne disent rien des autres saisons.
