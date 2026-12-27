# État de l'archive en ligne

Contrôle du 2026-12-27 00:09 UTC, exécution `52029456268.1`, code `f96dfc1`.
La base est reconstruite à partir de cette branche seulement : seules les captures de la collecte en ligne y figurent.

| Élément | Valeur |
| --- | --- |
| Statut G1 | Accepté par décision (docs/decisions/0008-ouverture-g1.md) |
| Résultat du calcul | À revoir |
| Points à surveiller | heures sans lot ou sans valeur sur les 168 de la fenêtre |
| Fenêtre examinée | du 2026-12-20 00:00 UTC au 2026-12-27 00:00 UTC |
| Échéances de 15 minutes manquées | 0 |
| Exécutions en ligne importées | ok 1444, skipped 39, stale 45 |
| Captures brutes | 1489 ; intégrité PASS (1489 gzip relus) |
| Dernière capture reçue | 2026-12-27 00:04 UTC |
| Dernier lot du fournisseur | 2026-12-26 22:50 UTC |
| Import de la branche | complet |

## Heures couvertes par site, sur 168

| Site | Établissement | Heures avec un lot | Occupation | Patients en attente | Patients présents |
| --- | --- | --- | --- | --- | --- |
| 51218394 | HÔPITAL DE CHICOUTIMI | 166 | 166 | 154 | 154 |
| 51221364 | HÔPITAL DE LA BAIE | 166 | 166 | 154 | 154 |
| 51224541 | HÔPITAL ET CENTRE DE RÉADAPTATION DE JONQUIÈRE | 166 | 166 | 154 | 154 |

Les trois dernières colonnes comptent les heures avec une valeur : un lot peut arriver sans nombre de patients.

La décision G1 est une revue humaine documentée ; ce contrôle ne l'ouvre ni ne la ferme.
