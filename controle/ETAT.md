# État de l'archive en ligne

Contrôle du 2026-12-23 08:52 UTC, exécution `51291136564.1`, code `b38e742`.
La base est reconstruite à partir de cette branche seulement : seules les captures de la collecte en ligne y figurent.

| Élément | Valeur |
| --- | --- |
| Statut G1 | Accepté par décision (docs/decisions/0008-ouverture-g1.md) |
| Résultat du calcul | À revoir |
| Points à surveiller | heures sans lot ou sans valeur sur les 168 de la fenêtre |
| Fenêtre examinée | du 2026-12-16 08:00 UTC au 2026-12-23 08:00 UTC |
| Échéances de 15 minutes manquées | 0 |
| Exécutions en ligne importées | ok 1094, skipped 28, stale 41 |
| Captures brutes | 1135 ; intégrité PASS (1135 gzip relus) |
| Dernière capture reçue | 2026-12-23 08:49 UTC |
| Dernier lot du fournisseur | 2026-12-23 07:50 UTC |
| Import de la branche | complet |

## Heures couvertes par site, sur 168

| Site | Établissement | Heures avec un lot | Occupation | Patients en attente | Patients présents |
| --- | --- | --- | --- | --- | --- |
| 51218394 | HÔPITAL DE CHICOUTIMI | 165 | 165 | 146 | 146 |
| 51221364 | HÔPITAL DE LA BAIE | 165 | 165 | 146 | 146 |
| 51224541 | HÔPITAL ET CENTRE DE RÉADAPTATION DE JONQUIÈRE | 165 | 165 | 146 | 146 |

Les trois dernières colonnes comptent les heures avec une valeur : un lot peut arriver sans nombre de patients.

La décision G1 est une revue humaine documentée ; ce contrôle ne l'ouvre ni ne la ferme.
