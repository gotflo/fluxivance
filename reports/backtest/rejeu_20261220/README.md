# Rejeu de LightGBM sur une semaine de relevés réels

**20 décembre 2026.** Rejeu **rétrospectif** : aucune de ces prévisions n'a été scellée avant son échéance. Il sert à vérifier le modèle dans les conditions du service, avant sa mise en ombre ([ADR 0009](../../../docs/decisions/0009-modeles-en-ombre.md)).

## En bref

- Modèle appris sur les données connues au 13 décembre à 08 h UTC, puis rejoué sur les lots du 13 au 20 décembre, 27 combinaisons (3 hôpitaux, 3 mesures, 1, 3 et 6 heures).
- **Sur cette semaine, LightGBM ne fait pas mieux que le dernier relevé connu à 1 heure et à 3 heures.** À 6 heures, son erreur est plus basse de 10 %, et de 6 % seulement contre le meilleur modèle simple.
- Ses intervalles prévus à 80 % ne couvrent que 70 % des relevés à 6 heures : ils sont trop étroits quand la période change.
- C'est moins bon que dans le [comparatif rétrospectif](../apprentissage_classique_20261212/README.md) du 12 décembre. Le mode ombre est donc la bonne étape : mesurer sans afficher.

## Résultats

| Horizon | Erreur LightGBM / dernier relevé | Même rapport au comparatif du 12 décembre | Mieux | Égal | Moins bien | Couverture à 80 % |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 h | 1,063 | 0,932 | 0 | 6 | 3 | 79,6 % |
| 3 h | 1,005 | 0,813 | 1 | 8 | 0 | 75,5 % |
| 6 h | 0,897 | 0,702 | 2 | 7 | 0 | 69,5 % |

Rapport : moyenne géométrique des 9 combinaisons, sous 1 quand LightGBM se trompe moins. « Mieux » et « moins bien » : l'intervalle à 90 % de l'écart d'erreur exclut zéro. Détail par hôpital et par mesure : [rejeu.md](rejeu.md), [rejeu.json](rejeu.json).

Le dernier relevé connu n'est pas toujours le meilleur modèle simple. À 6 heures, la valeur de la veille ou de la semaine passée lui est parfois préférable pour les nombres de patients. Contre le modèle simple qui résiste le mieux dans chaque combinaison, sur les mêmes échéances :

| Horizon | Erreur LightGBM / meilleur modèle simple | Mieux | Égal | Moins bien |
| ---: | ---: | ---: | ---: | ---: |
| 1 h | 1,063 | 0 | 6 | 3 |
| 3 h | 1,005 | 1 | 8 | 0 |
| 6 h | 0,936 | 3 | 5 | 1 |

Ce meilleur modèle est choisi après coup, sur la semaine rejouée : la comparaison est sévère pour LightGBM.

## Méthode

- Le contexte de chaque lot est construit par le code du service, une minute après la première réception du lot : seules les révisions connues à cet instant y entrent.
- Le résultat est comparé à la dernière révision du relevé visé, avec les mêmes refus que le registre pour une valeur incohérente.
- Un décalage d'une heure entre les archives et les relevés du service aurait pu expliquer l'écart avec le comparatif. Vérifié : déplacer le calendrier d'une ou deux heures n'améliore pas les résultats de façon cohérente.

## Limites

- Une seule semaine, juste avant les fêtes, avec 105 à 162 échéances par combinaison et des heures voisines qui se ressemblent.
- Les nombres de patients manquent dans un quart des heures environ, à cause du fournisseur ([ADR 0008](../../../docs/decisions/0008-ouverture-g1.md)).
- Les anciens naïfs de version 1 n'auraient rien prévu de la semaine : ils exigent 168 heures sans trou.

## Reproduire

```powershell
$env:OMP_NUM_THREADS = "1"
```

```powershell
python -m ml.classical.train --archives boussole=FICHIER github=FICHIER --database --allow-real-data --until 2026-12-13T08:00:00+00:00 --out DOSSIER
```

```powershell
python -m ml.evaluation.replay --bundle DOSSIER/VERSION --start 2026-12-13T08:00:00+00:00 --end 2026-12-20T08:00:00+00:00 --allow-real-data --out reports/backtest/rejeu_20261220
```
