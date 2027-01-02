# ADR 0017 : garder les archives historiques hors de la base

Décision du 2 janvier 2027, prise par le responsable du projet. **Statut : acceptée.** Elle s'écarte du cahier des charges, qui prévoit un import historique contrôlé (F04, jalon G2). Aucun coût ni droit n'est modifié.

## Contexte

Deux archives qualifiées couvrent les trois hôpitaux du 10 août au 2 décembre 2026, juste avant le début de la collecte, le 3 décembre. Elles servent déjà : l'apprentissage de LightGBM les lit directement, avec leur empreinte. Seul leur import dans la base du site n'a pas été fait.

Ces archives ne valent pas nos relevés :

- l'heure où chaque chiffre a été connu n'y figure pas ;
- chaque lot y est rangé à l'heure pleine, celui de 4 h 50 à 4 h 00 ;
- l'une des deux ne contient ni le nombre de civières ni les durées de séjour.

## Ce que l'import apporterait au site

Le site dit « comme d'habitude » quand le chiffre tombe dans la fourchette des 30 derniers jours à la même heure. Cette fourchette doit contenir un jour sur deux. Elle a été refaite pour chaque relevé du 10 novembre au 2 janvier, avec les seuls jours précédents.

| Mesure | Fenêtre | Relevés dans la fourchette | Erreur par rapport à 30 jours |
| --- | --- | ---: | ---: |
| En attente (2 423 relevés) | 30 jours | 48,5 % | |
| | 60 jours | 51,5 % | 2,9 % de moins |
| | Tout depuis août | 51,6 % | 2,8 % de moins |
| Présents (2 423) | 30 jours | 48,0 % | |
| | 60 jours | 51,0 % | 1,5 % de moins, non établi |
| | Tout depuis août | 52,0 % | 0,8 % de moins, non établi |
| Civières (2 673) | 30 jours | 54,2 % | |
| | 60 jours | 56,6 % | 2,0 % de moins |
| | Tout depuis août | 57,5 % | 0,1 % de plus, non établi |

« Non établi » : l'intervalle à 90 %, tiré par semaines de jours entiers, contient zéro. L'erreur est la perte quantile des deux bornes.

La phrase du site est donc juste avec 30 jours. Deux mois font un peu mieux, cinq mois pas davantage. Or la collecte aura ses propres 60 jours le 1er février 2027.

## Décision

1. Ne pas importer les archives dans la base. Elle ne garde que des relevés reçus en direct, avec leur vraie heure de réception.
2. Continuer de les lire comme fichiers, empreinte vérifiée, pour l'apprentissage et les études.
3. En février, passer la fenêtre de « d'habitude » de 30 à 60 jours avec nos propres relevés, après avoir mesuré le poids de la lecture sur la petite machine.

## Ce que l'on perd

Les courbes et l'assistant ne remontent pas avant le 3 décembre 2026.

## Quand y revenir

Si une page doit montrer les saisons, ou si une archive avec l'heure de réception de chaque chiffre devient disponible.

## Refaire le calcul

`python -m ml.evaluation.usual_range --archives boussole=A.csv github=B.csv --site-url https://ADRESSE --allow-real-data`

Le résultat bouge un peu à chaque fois : il compte aussi les relevés publiés depuis.
