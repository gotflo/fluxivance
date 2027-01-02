# État de l'archive en ligne

Contrôle du 2027-01-02 04:52 UTC, exécution `53250595649.1`, code `e888a47`.
La base est reconstruite à partir de cette branche seulement : seules les captures de la collecte en ligne y figurent.

| Élément | Valeur |
| --- | --- |
| Statut G1 | Accepté par décision (docs/decisions/0008-ouverture-g1.md) |
| Résultat du calcul | À revoir |
| Points à surveiller | heures sans lot ou sans valeur sur les 168 de la fenêtre ; échéances de 15 minutes manquées |
| Fenêtre examinée | du 2026-12-26 04:00 UTC au 2027-01-02 04:00 UTC |
| Échéances de 15 minutes manquées | 1 |
| Exécutions en ligne importées | ok 2044, skipped 55, stale 45 |
| Captures brutes | 2089 ; intégrité PASS (2089 gzip relus) |
| Dernière capture reçue | 2027-01-02 04:49 UTC |
| Dernier lot du fournisseur | 2027-01-02 03:50 UTC |
| Import de la branche | complet |

## Heures couvertes par site, sur 168

| Site | Établissement | Heures avec un lot | Occupation | Patients en attente | Patients présents |
| --- | --- | --- | --- | --- | --- |
| 51218394 | HÔPITAL DE CHICOUTIMI | 168 | 168 | 168 | 168 |
| 51221364 | HÔPITAL DE LA BAIE | 168 | 167 | 167 | 167 |
| 51224541 | HÔPITAL ET CENTRE DE RÉADAPTATION DE JONQUIÈRE | 168 | 168 | 168 | 168 |

Les trois dernières colonnes comptent les heures avec une valeur : un lot peut arriver sans nombre de patients.

La décision G1 est une revue humaine documentée ; ce contrôle ne l'ouvre ni ne la ferme.
