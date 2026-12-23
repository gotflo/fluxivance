# Qualification des ressources hospitalières de Saguenay

Cette annexe conserve les résultats du premier diagnostic du 3 décembre 2026. Le relevé JSON de Temps aux Urgences a permis de démarrer l'archivage des trois permis. Les deux premières captures du CSV ministériel des personnes présentes étaient inutilisables par site. Deux captures ultérieures ont permis de qualifier son usage complémentaire. Les archives tierces fournissent un historique rétrospectif dont la disponibilité passée au cutoff demeure inconnue. [Décision et preuves actualisées](../revue_s1_20261203/revue.md)

## Relevé du miroir et contrôle par installation

Le premier diagnostic a reçu un JSON v1.0 de 71 312 octets avec 120 permis distincts. Le lot indique `msssUpdatedAt = dataUpdatedAt = 2026-12-03T04:50:00Z` et `stale = false`. Le contrôle a commencé à 06:03:51 UTC, environ 74 minutes après l'heure déclarée. Le téléchargement suivant commence à 06:03:51,879 UTC. Le diagnostic d'amorçage ne journalise pas la fin du transfert à la milliseconde. L'archive opérationnelle doit dater elle-même sa réception.

| Installation et permis | En attente d'un médecin | Présents | Civières occupées / fonctionnelles | Occupation publiée |
| --- | ---: | ---: | ---: | ---: |
| Chicoutimi, 51218394 | 32 | 71 | 40 / 41 | 98 % |
| Jonquière, 51224541 | 15 | 29 | 14 / 16 | 88 % |
| La Baie, 51221364 | 9 | 19 | 5 / 7 | 71 % |

Les deux répertoires CSV contiennent une entrée par permis et concordent sur les noms et la région. Les coordonnées du répertoire GitHub concordent avec le JSON sur les trois sites. Le ratio entre civières occupées et fonctionnelles donne le taux publié à l'arrondi entier. Les comptes d'attente sont inférieurs ou égaux aux présents.

La fiche publique de Chicoutimi affichait les trois mêmes valeurs au 2 décembre à 23 h 50, heure de Saguenay. Les fiches de Jonquière et de La Baie affichaient un relevé de 20 h 50 et des valeurs plus anciennes. Un autre contrôle sur l'API historique publiée par Boussole Santé a retrouvé les neuf valeurs du tableau pour le 2 décembre à 23 h, soit 04:00 UTC. Ces diffuseurs reprennent tous deux la source ministérielle. [Fiche de Chicoutimi](https://patient.quebec/en/hospitals/51218394-hopital-de-chicoutimi), [Fiche de Jonquière](https://patient.quebec/hopitaux/51224541-hopital-et-centre-de-readaptation-de-jonquiere), [Fiche de La Baie](https://patient.quebec/hopitaux/51221364-hopital-de-la-baie), [Copies et horodatages de l'API de comparaison](historique_comparaison_http.json)

**Précision temporelle.** Le miroir décrit `msssUpdatedAt` comme une extraction. Les CSV ministériels séparent l'heure du portrait et la diffusion. Le fichier du ministère reçu à 06:03 UTC portait un portrait à 05:00 UTC et une diffusion à 05:50 UTC. Le relevé du miroir correspond à une heure précédente selon la comparaison Boussole. Le JSON ne contient aucun instant propre à chaque installation et son lien interne de provenance renvoie à un jeu quotidien. Conserver son heure de lot et son libellé intacts. La correspondance observée avec une heure ronde ne justifie aucune soustraction automatique de 50 minutes. Pour une décision à un instant donné, seule la première réception locale vérifiable établit la disponibilité. [Contrat du miroir](https://patient.quebec/donnees), Dictionnaire ministériel, pages 3 et 5 (`msss_methode_c559346652f5.pdf`, conservé hors dépôt)

## Décisions sur les sept ressources

| Ressource | Contrôle sur les octets du diagnostic initial | Décision et usage |
| --- | --- | --- |
| patient_quebec | JSON UTF-8, version 1.0. Un instant pour chacun des trois sites. Champs d'attente, présence, occupation, civières, séjours prolongés et durées disponibles. | Qualifié pour l'archivage des relevés du miroir. L'API publique sans clé demande un espacement d'au moins cinq minutes. La cadence V6 est de quinze minutes. |
| msss_stretchers | CSV UTF-8 avec BOM, 9 colonnes et 118 permis. Un portrait seulement malgré le nom « 7jours ». Les trois sites figurent dans le fichier. | Qualifié pour les civières et le calcul du taux. Source complémentaire, sans activation du collecteur. Les comptes d'attente et de présence sont absents du schéma. |
| msss_people | CSV décodé en Windows-1252, 17 colonnes, une ligne pour l'ensemble du Québec. Permis vide et marqueur textuel d'indisponibilité sur les mesures. | Écarté du pilote pour les lots contrôlés. Aucun remplacement des valeurs par zéro. |
| boussole_archive | CSV UTF-8, 11 colonnes, 243 806 lignes pour 120 permis. Dates locales du 10 août à 14 h au 3 novembre à 22 h. | Qualifié pour les analyses historiques aux heures non ambiguës. Les trois cibles et six variables de contexte sont disponibles. Les durées du fichier sont en minutes. |
| boussole_sites | CSV UTF-8, 5 colonnes, 120 entrées et 120 permis distincts. | Qualifié pour la correspondance permis, installation, établissement et région. Aucune période de validité fournie. |
| github_archive | CSV UTF-8, 9 colonnes, 255 782 lignes pour 120 permis. Dates locales du 2 septembre à 6 h au 1er décembre à 23 h. | Qualifié pour les trois cibles historiques sous réserve de dédoublonnage avec Boussole. Le README annonce encore 30 115 lignes et une fin en septembre. Les métriques de ce rapport proviennent du fichier épinglé. |
| github_sites | CSV UTF-8, 9 colonnes, 120 entrées et 120 permis distincts. Les trois coordonnées sont renseignées. | Qualifié pour le référentiel daté par sa version Git. Aucune date de début de validité des coordonnées. |

Le contrôle du MSSS a été répété à 08:48 UTC. Pour le portrait de 07:00 UTC, diffusé à 07:50 UTC, le CSV des civières contient 120 entrées, dont les trois permis, alors que le fichier des personnes contient encore une ligne provinciale sans permis. La plage entre ces deux contrôles ne constitue pas une série complète. La fiche du ministère signale des difficultés d'affichage des dates sur le portail, une latence supplémentaire et des indisponibilités dans certaines autres régions. [Second téléchargement et empreintes](recontrole_msss/20261203T084824511657Z/audit.json), Métadonnées officielles (`msss_metadonnees_0cef82c75531.json`, conservé hors dépôt)

## Couverture horaire et rapprochement des archives

| Source et heures attendues | Chicoutimi | Jonquière | La Baie |
| --- | ---: | ---: | ---: |
| Boussole, 2 050 h | 2 023 h (98,68 %) | 2 030 h (99,02 %) | 2 029 h (98,98 %) |
| GitHub, 2 179 h | 2 120 h (97,29 %) | 2 129 h (97,71 %) | 2 130 h (97,75 %) |

Chaque cellule compte les heures valides pour chacune des trois cibles, qui partagent ici le même masque. Le dénominateur comprend chaque heure UTC de la première à la dernière heure du fichier pour les sites pilotes, bornes comprises. Boussole couvre du 10 août à 18:00 UTC au 4 novembre à 03:00 UTC. GitHub couvre du 2 septembre à 10:00 UTC au 2 décembre à 04:00 UTC. Le changement d'heure du 1er novembre rend deux instants possibles pour « 01:00 ». Chaque archive ne fournit qu'une ligne sans décalage par permis pour cette heure civile. Cette ligne est conservée dans le brut et exclue de la série UTC. Les deux créneaux réels restent dans le dénominateur.

Sur les trois sites, aucune clé UTC dupliquée ni aucun conflit interne n'ont été observés. Boussole comporte 19 heures sans ligne UTC attribuable par site, auxquelles s'ajoutent respectivement 8, 1 et 2 heures à valeur nulle. Pour GitHub, il manque 48 heures attribuables par site et les valeurs nulles représentent respectivement 11, 2 et 1 heures. Des zéros véritables et des taux supérieurs à 100 % sont conservés. Le maximum observé à La Baie est de 157 % dans les deux archives. Aucun taux Boussole renseigné sur une heure retenue d'un des trois permis ne diffère du ratio des civières de plus d'un demi-point.

Les deux archives ont 1 490 clés UTC en commun par site. Pour chacune des trois cibles, les paires renseignées sont identiques sur 1 483 heures à Chicoutimi, 1 489 à Jonquière et 1 489 à La Baie. Les 7, 1 et 1 autres paires sont vides des deux côtés. La complémentarité provient des dates hors chevauchement. À l'import, conserver l'origine de chaque fichier, réunir les observations identiques et isoler toute divergence ultérieure.

Le tableau des 93 séries détaille valeur minimale et maximale, zéros, valeurs supérieures à 100 %, trous, doublons, conflits et couverture par saison sur la fenêtre reçue. L'encodage `utf-8-sig` du diagnostic sait lire l'UTF-8 avec ou sans BOM. Pour les CSV hospitaliers inspectés, seul le CSV ministériel des civières commence effectivement par un BOM. La couverture du miroir porte sur un instant. Les colonnes que le CSV des civières ne publie pas sont signalées comme absentes. Les tables de sites figurent dans le JSON de qualité car elles n'ont pas de cadence horaire. [Détail de couverture](coverage.csv), [Schémas, permis, valeurs et chevauchements](quality_hospital.json)

## Droits, provenance et reproductibilité

Le catalogue ministériel, jeu `d4541afe-9391-44bf-a78f-dae3c9cf1217`, indique la licence CC BY 4.0. Citer le ministère et le jeu horaire dans Données Québec, conserver le lien de licence et signaler les transformations, notamment le calcul du taux. Le miroir autorise l'usage de son API et demande un lien vers patient.quebec pour son travail d'agrégation. Boussole décrit les extraits comme librement accessibles et demande de citer le MSSS. Le dépôt GitHub conserve la licence d'origine sur les données et distingue le code sous MIT. Les ressources payantes n'ont pas été utilisées. [Fiche du ministère](https://www.donneesquebec.ca/recherche/dataset/fichier-horaire-des-donnees-de-la-situation-a-l-urgence), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr), [Conditions du miroir](https://patient.quebec/donnees), [Conditions Boussole](https://sante.handled.tools/donnees), [Notice du dépôt, version vérifiée](https://github.com/Arephan/quebec-er-wait-times/blob/0761254ea7c4ca0957cb90d066ed8e92e0547009/README.md#source-and-licence)

Le clone public est épinglé au commit `0761254ea7c4ca0957cb90d066ed8e92e0547009`, daté du 2 décembre à 06:59:56 UTC. Les SHA-256 des deux blobs Git extraits avec `git show` sont identiques aux octets téléchargés sur les URL de branche. Les URLs épinglées sont consignées dans le registre. Les historiques n'offrent pas de `known_at` ligne par ligne. Le code d'actualisation amont fusionne selon l'heure civile et le permis. Une révision de la même heure peut remplacer l'état précédent. Le seuil de 60 jours et 80 % de couverture peut être examiné sur ces fenêtres, sans constituer une qualification du modèle, de sa disponibilité historique, d'une année complète ou d'une évaluation prospective.

Commandes utilisées depuis la racine du projet, pour la collecte de provenance et le profilage des sept bruts du diagnostic initial.

```powershell
git -c credential.interactive=false clone --depth 1 https://github.com/Arephan/quebec-er-wait-times.git reports/data_audit/hopitaux/github
git -C reports/data_audit/hopitaux/github show -s --format='%H %aI %cI' HEAD
python reports/data_audit/hopitaux/preuves_http.py
python -X utf8 scripts/profile_hospitals.py reports/data_audit/20261203T060351511184Z --out reports/data_audit/hopitaux
python -m unittest discover -s tests -p test_hospital_profile.py -v
python -X utf8 scripts/audit_sources.py --config config/sources.yaml --source msss_people --source msss_stretchers --out reports/data_audit/hopitaux/recontrole_msss
```

Le profilage vérifie les SHA-256 des bruts avant lecture. Le test du changement d'heure, celui de la diffusion après minuit et celui des zéros, valeurs absentes, conflits et taux supérieurs à 100 % ont tous réussi sur des fixtures synthétiques. Les commandes de téléchargement datent leurs résultats. Pour reproduire les chiffres ci-dessus, employer les bruts conservés lors du diagnostic initial, ainsi que les règles `America/Toronto` de la base tzdata 2025.2 utilisée pour le profilage. [Diagnostic source](../20261203T060351511184Z/audit.json), [Manifestes HTTP des preuves](preuves_http_20261203T060344268691Z.json), [Décisions du registre](registry_patch.json)
