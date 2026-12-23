# Sources de données

D'où viennent les données, ce qu'on a le droit d'en faire et ce qui leur manque. Le registre qui fait foi est [`config/sources.yaml`](../config/sources.yaml) ; les preuves sont dans le [rapport de qualification](../reports/data_audit/qualification.md).

## La source en service

| | |
| --- | --- |
| Fournisseur | Ministère de la Santé et des Services sociaux du Québec (MSSS), diffusé par [Temps aux Urgences](https://patient.quebec/donnees) |
| Adresse | `https://patient.quebec/api/public/v1/urgences` |
| Licence | CC BY 4.0, avec mention du MSSS et de patient.quebec |
| Rythme | Un lot par heure environ, lu toutes les 15 minutes |
| Hôpitaux | Jonquière (51224541), Chicoutimi (51218394), La Baie (51221364) |
| Mesures affichées | Patients en attente d'un médecin, patients présents, occupation des civières |

Ce sont des comptes à un moment donné, pas des arrivées ni des temps d'attente. L'occupation est le rapport entre civières occupées et civières fonctionnelles. Elle peut dépasser 100 %.

## Ce qui manque dans le flux

- Certaines heures n'ont aucun lot : 3 sur 168 lors de la revue du 20 décembre 2026.
- Certains lots arrivent sans nombre de patients, surtout vers 5 h et 6 h à Saguenay. L'occupation, elle, est publiée.
- Des valeurs sont parfois retirées après coup. Les deux versions sont gardées, la dernière fait foi.

Un trou reste un trou : rien n'est reconstitué. Le détail est dans l'[ADR 0008](decisions/0008-ouverture-g1.md).

## Les treize ressources examinées

| Ressource | Décision | Usage |
| --- | --- | --- |
| `patient_quebec` | Qualifiée, active | Collecte en continu |
| `msss_stretchers`, `msss_people` | Qualifiées | Fichiers officiels du MSSS, servent à recouper le flux |
| `boussole_archive`, `github_archive` | Qualifiées | Historique du 10 août au 2 décembre 2026, pour l'apprentissage et les comparatifs |
| `boussole_sites`, `github_sites` | Qualifiées | Identité et position des hôpitaux |
| `eccc_swob_sample`, `eccc_climate_sample` | Droits vérifiés, désactivées | Météo d'Environnement et Changement climatique Canada : étudiée, sans gain mesuré ([ADR 0010](decisions/0010-meteo-et-alerte.md)) |
| `saaq` | Droits vérifiés, désactivée | Accidents de 2011 à 2022, par région seulement |
| `mtmd`, `saguenay_road` | Droits vérifiés, désactivées | Travaux et entraves : fuseau et fins de validité à éclaircir |
| `hydro_meteo` | Écartée | Licence non commerciale |

Les sept ressources hospitalières remontent toutes au MSSS. Elles se recoupent, mais aucune n'est une mesure indépendante.

## Ajouter une source

Une réponse HTTP 200 ne vaut ni licence ni validation. Une source passe par ces étapes, dans l'ordre :

1. **Documentée** : adresse, fournisseur, licence annoncée.
2. **Téléchargée** : code HTTP, taille, date, empreinte SHA-256.
3. **Analysée** : colonnes, unités, fuseau, période, trous, doublons.
4. **Droits vérifiés** : licence lue, usage permis, mention à afficher.
5. **Qualifiée** : décision écrite, avec sa portée. Aucun script ne la prend à votre place.

```powershell
.\.venv\Scripts\python.exe scripts/audit_sources.py --config config/sources.yaml --out reports/data_audit
```

Cette commande fait les étapes 2 et 3. Les autres demandent de lire et de décider.

## Où sont les fichiers

- Les fichiers bruts restent dans `data/`, hors de Git.
- La copie publique de la collecte est dans la branche [`archive`](https://github.com/gotflo/fluxivance/tree/archive), avec son format décrit dans le [guide de la collecte en ligne](../infra/COLLECTE_EN_LIGNE.md).
- Les empreintes, manifestes et analyses sont dans [`reports/data_audit`](../reports/data_audit).
