# État de l'archive en ligne

Contrôle du 2026-12-23 09:52 UTC, exécution `51302543053.1`, code `31717d6`.
La base est reconstruite à partir de cette branche seulement : seules les captures de la collecte en ligne y figurent.

| Élément | Valeur |
| --- | --- |
| Statut G1 | Accepté par décision (docs/decisions/0008-ouverture-g1.md) |
| Résultat du calcul | À revoir |
| Points à surveiller | heures sans lot ou sans valeur sur les 168 de la fenêtre ; aucun lot frais du fournisseur |
| Fenêtre examinée | du 2026-12-16 09:00 UTC au 2026-12-23 09:00 UTC |
| Échéances de 15 minutes manquées | 0 |
| Exécutions en ligne importées | ok 1095, skipped 28, stale 44 |
| Captures brutes | 1139 ; intégrité PASS (1139 gzip relus) |
| Dernière capture reçue | 2026-12-23 09:49 UTC |
| Dernier lot du fournisseur | 2026-12-23 07:50 UTC |
| Import de la branche | complet |

## Heures couvertes par site, sur 168

| Site | Établissement | Heures avec un lot | Occupation | Patients en attente | Patients présents |
| --- | --- | --- | --- | --- | --- |
| 51218394 | HÔPITAL DE CHICOUTIMI | 164 | 164 | 145 | 145 |
| 51221364 | HÔPITAL DE LA BAIE | 164 | 164 | 145 | 145 |
| 51224541 | HÔPITAL ET CENTRE DE RÉADAPTATION DE JONQUIÈRE | 164 | 164 | 145 | 145 |

Les trois dernières colonnes comptent les heures avec une valeur : un lot peut arriver sans nombre de patients.

La décision G1 est une revue humaine documentée ; ce contrôle ne l'ouvre ni ne la ferme.
