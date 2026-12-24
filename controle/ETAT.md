# État de l'archive en ligne

Contrôle du 2026-12-24 18:52 UTC, exécution `51647518641.1`, code `f96dfc1`.
La base est reconstruite à partir de cette branche seulement : seules les captures de la collecte en ligne y figurent.

| Élément | Valeur |
| --- | --- |
| Statut G1 | Accepté par décision (docs/decisions/0008-ouverture-g1.md) |
| Résultat du calcul | À revoir |
| Points à surveiller | heures sans lot ou sans valeur sur les 168 de la fenêtre |
| Fenêtre examinée | du 2026-12-17 18:00 UTC au 2026-12-24 18:00 UTC |
| Échéances de 15 minutes manquées | 0 |
| Exécutions en ligne importées | ok 1227, skipped 32, stale 45 |
| Captures brutes | 1272 ; intégrité PASS (1272 gzip relus) |
| Dernière capture reçue | 2026-12-24 18:49 UTC |
| Dernier lot du fournisseur | 2026-12-24 17:50 UTC |
| Import de la branche | complet |

## Heures couvertes par site, sur 168

| Site | Établissement | Heures avec un lot | Occupation | Patients en attente | Patients présents |
| --- | --- | --- | --- | --- | --- |
| 51218394 | HÔPITAL DE CHICOUTIMI | 166 | 166 | 149 | 149 |
| 51221364 | HÔPITAL DE LA BAIE | 166 | 166 | 149 | 149 |
| 51224541 | HÔPITAL ET CENTRE DE RÉADAPTATION DE JONQUIÈRE | 166 | 166 | 149 | 149 |

Les trois dernières colonnes comptent les heures avec une valeur : un lot peut arriver sans nombre de patients.

La décision G1 est une revue humaine documentée ; ce contrôle ne l'ouvre ni ne la ferme.
