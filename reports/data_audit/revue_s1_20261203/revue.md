# Revue de la phase S1 du 3 décembre 2026

**Décision à 15 h 33 à Saguenay (20 h 33 UTC) : G1 incomplet.** Les trois hôpitaux sont qualifiés pour l'archivage. Le worker fonctionne sur le poste et les 29 réceptions ont passé la relecture intégrale. La première requête date de 03 h 52 aujourd'hui et quatre heures de réception sont vides. La recette V6.0 demande sept jours de collecte. Le projet poursuit S1. [Preuve horodatée de la recette](verification_archive_20261203T203319026251Z.json), [Critères F02 et G1](../../../docs/CAHIER_DES_CHARGES.md#tests-et-critères-de-recette)

## Vérification des trois hôpitaux

Deux lots du CSV public des personnes présentes contiennent chacun 137 lignes, 120 permis distincts et exactement une ligne pour chacun des trois pilotes. Lors des contrôles antérieurs de 06 h 03 et 08 h 48 UTC, le même fichier ne contenait qu'une ligne provinciale. Le ministère le distribue sous CC BY 4.0. Sa qualification couvre l'analyse des portraits renseignés après vérification du permis, de l'heure et des mesures. Le collecteur automatique continue d'utiliser le miroir Temps aux Urgences. [Preuve des droits et des URL officielles](licence_msss.json), [Quatre téléchargements et qualité par permis](msss/qualite_cumulee.json), [Conditions du miroir](https://patient.quebec/donnees)

| Installation | Permis | En attente à 09 h | Présents à 09 h | Occupation à 09 h | En attente à 14 h | Présents à 14 h | Occupation à 14 h |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Chicoutimi | 51218394 | 26 | 89 | 127 % (52/41) | 26 | 81 | 122 % (50/41) |
| Jonquière | 51224541 | 13 | 36 | 125 % (20/16) | 23 | 40 | 100 % (16/16) |
| La Baie | 51221364 | 6 | 12 | 57 % (4/7) | 5 | 9 | 29 % (2/7) |

Les heures du tableau sont celles des portraits en heure de Saguenay. Le MSSS a diffusé ces lots à 09 h 50 et 14 h 50. Le miroir a été reçu localement à 10 h 29 et 15 h 18. Pour chacun des deux lots, **27 comparaisons sur 27** concordent avec le CSV des personnes et **15 sur 15** avec le CSV des civières. Le taux est recalculé puis comparé au pourcentage entier du miroir avec une tolérance d'arrondi d'un demi-point. Les durées moyennes de séjour comparées portent sur la veille. Ces comparaisons contrôlent deux diffusions d'une même information du MSSS. Pour tout traitement prospectif, la disponibilité commence à la réception locale documentée. [Comparaison de 09 h](rapprochement_msss.json), [Comparaison de 14 h](rapprochement_msss_2030.json), [Documentation et note méthodologique du ministère](https://www.donneesquebec.ca/recherche/dataset/fichier-horaire-des-donnees-de-la-situation-a-l-urgence)

## Couverture et fonctionnement du collecteur

| Contrôle | Résultat mesuré au pointage |
| --- | --- |
| Réceptions, observations et révisions | 29 passages HTTP 200, 29 gzip distincts dont le contenu et l'empreinte ont été vérifiés. Neuf heures de lot distinctes pour chacun des trois sites, soit 27 observations enregistrées. |
| Horaires | Premier passage à 08:52:07 UTC, dernier brut reçu à 20:33:07 UTC. Le lot le plus récent indique 19:50 UTC. Il était frais au contrôle. |
| Heures civiles de réception | 8 sur les 12 heures closes incluses depuis le début. L'heure courante est exclue. Les 4 heures de 11:00 inclus à 15:00 UTC exclu sont vides. |
| Cadence de 15 minutes | 18 intervalles entiers manqués après l'échéance de 10:55 UTC. Écart maximal entre deux passages de 4 h 48 min 57 s, arrondi à 4 h 49. Le journal Windows enregistre la veille et la reprise. |
| Fonctionnement après redémarrage | 19 captures postérieures aux dix premiers lots enregistrent les permis, le territoire et le fuseau dans leur contrat. Les passages automatiques ont repris sur leur échéancier. |

Le vérificateur rejoue chaque JSON avec la sélection de permis du lot, contrôle les valeurs et les révisions, relie les journaux et les empreintes, puis calcule séparément les heures de réception et les heures de mesure. Les dix premières sélections sont documentées par le registre Git initial. Les six premiers bruts précèdent également le lien entre lot et contrat de droits. Ils restent identifiés dans le rapport. Les heures manquées ne sont pas remplies. [Relecture des 29 captures](verification_archive_20261203T203319026251Z.json), [Configuration initiale de relecture](../../../config/archive_legacy_scope.json), [Événements de veille](../veille_windows.json)

## Sources et couverture

Les douze ressources désactivées ont été retéléchargées par le script d'audit. Le worker a interrogé la treizième sur son échéance normale. Le second passage ministériel a également enregistré l'heure de fin des deux téléchargements. Le registre compte **sept sources qualifiées pour un usage défini, cinq dont les droits ont été vérifiés et une écartée**. Une seule alimente le collecteur. [Manifeste des douze ressources](reseau/20261203T153554263791Z/audit.json), [Second contrôle des CSV](reseau/20261203T203038126318Z/audit.json), [Registre des treize décisions](../../../config/sources.yaml)

| Ressources | Décision et limites vérifiées |
| --- | --- |
| Miroir hospitalier et deux CSV ministériels | Miroir actif. Deux CSV qualifiés en complément. Les quatre CSV de civières contiennent les trois permis. Deux des quatre CSV des personnes permettent un contrôle par installation. |
| Boussole et GitHub, deux archives et deux référentiels | Les quatre nouveaux téléchargements correspondent octet pour octet aux premiers. Les archives contiennent respectivement 243 806 et 255 782 lignes. Le recouvrement et la disponibilité historique inconnue au cutoff limitent leur usage. |
| ECCC, observations et climat | Deux échantillons GeoJSON de Bagotville accessibles. Les 40 séries de l'audit météo ont été recalculées sur les bruts conservés. Les deux connecteurs restent désactivés pendant la qualification opérationnelle. |
| Hydro-Québec | Licence CC BY-NC 4.0. Source écartée du périmètre produit. Les données locales contrôlées s'arrêtent le 2 juillet 2026. |
| SAAQ | Les douze CSV annuels de 2011 à 2022 ont été relus. Les empreintes et les totaux concordent avec le premier audit, dont 81 280 rapports en région 02 sur 1 717 407 au Québec. L'usage retenu se limite aux agrégats historiques régionaux. |
| MTMD et Ville de Saguenay | 225 entités provinciales dont 2 mentionnent explicitement Saguenay, et 16 entraves municipales. Les deux GeoJSON contrôlés ont des identifiants distincts et des géométries linéaires valides. Les dates sans décalage UTC et les fins ouvertes limitent leur usage temporel. |

Le CSV consolidé compte 111 séries hospitalières distinctes. Ses lignes ministérielles compilent quatre contrôles ponctuels. Le rapport du worker mesure séparément la continuité de l'archive. [Couverture consolidée](../coverage.csv), [Intégrité des téléchargements](integrite_fichiers.json), [Documents de droits](droits.json), [Contrôles routiers](routes_actuelles.json), [Douze téléchargements SAAQ](saaq/requests.jsonl), [Couverture météo](../meteo/coverage.csv)

## Corrections et recette technique

| Contrôle | Résultat et preuve |
| --- | --- |
| Environnement | **PASS** pour Python 3.12.16, PostgreSQL 16.16 en UTF-8/UTC, l'import des dépendances du collecteur et la compatibilité des 26 paquets installés. Le volume de projet disposait de 39 730 614 272 octets libres. Docker et Compose sont **BLOCKED** sur ce poste. [Inventaire et commandes](environnement.json), [Dépendances](dependances.txt) |
| GPU et CUDA | **PASS** pour une addition effectuée sur la RTX 4060 Laptop, résultat 42 relu sur CPU. Le pilote expose l'API CUDA 13.3, le GPU dispose de 8 188 Mio. Inférence PyTorch GPU, Chronos-2, TimesFM et VRAM des modèles **NON EXÉCUTÉES** en S1. [Preuve CUDA](cuda.json) |
| Diagnostic de téléchargement | Détection des réponses interrompues, contrôle de la longueur annoncée et horodatage de fin de corps. Le profilage traite les deux durées moyennes du MSSS, y compris leur notation décimale. |
| Archive et droits | Migration locale `0003_contrat_requis` appliquée après l'essai en base isolée. PostgreSQL refuse une nouvelle capture sans contrat. Le dossier de bruts est limité au compte opérateur et à SYSTEM. Les 28 fichiers présents lors du contrôle des permissions avaient les droits attendus. Le serveur écoute sur la boucle locale. [Contrôles PostgreSQL et Windows](controle_exploitation.json) |
| Configuration et cadence | Un site supplémentaire a été ajouté par configuration sur fixture. La relecture préserve le périmètre de chaque capture. Le contrôle G1 signale les quarts d'heure manqués, les trous de mesure et les lots périmés. La commande stricte a renvoyé **3** pour cette fenêtre incomplète. |
| Tests | **PASS**, 27 tests avant modification puis 34 sous unittest. Le lancement de pytest depuis la racine découvrait aussi des tests du cache Alembic et s'arrêtait sur sept erreurs. Le fichier `pytest.ini` cible la suite du projet. **PASS**, 34 tests et 18 sous-tests sous pytest, avec PostgreSQL synthétique isolé. [Avant](tests_avant.txt), [Échec de découverte initial](pytest_decouverte_initiale.txt), [Unittest](tests_corriges.txt), [Pytest](pytest.txt) |
| Sauvegarde et restauration | **PASS** sur la dernière restauration locale vérifiée. Le dump et les gzip proviennent du même instantané logique. Huit tables, 28 fichiers, 27 observations et les droits du worker ont été contrôlés dans une base temporaire, retirée après vérification. Restauration et comparaison ont pris 8,36 s. Un sinistre avec perte du poste et les objectifs opérationnels RPO/RTO restent **NON EXÉCUTÉS**. [Preuve de restauration](restauration_20261203T203019018937Z.json) |

## Décision et prochaine revue

L'exploitation utilise PostgreSQL 16 natif sur ce poste pendant l'indisponibilité de Docker. La qualification du CSV ministériel a évolué à partir de deux nouveaux portraits. Le périmètre des trois hôpitaux, les droits d'utilisation et le calendrier V6.0 demeurent ceux du cahier des charges. Le test de restauration couvre la reprise locale sur le même poste.

La première fenêtre de sept jours d'ancienneté s'ouvrira le **10 décembre à 03 h 52, heure de Saguenay**. La décision G1 portera alors sur les journaux complets, la cadence, la couverture par site et par cible, les interruptions, la fraîcheur et l'intégrité. La veille mesurée peut prolonger la recette. **S2 attend cette décision.** [Commandes de reproduction](commandes.md), [Tickets et dépendances](../../../docs/BACKLOG.md), [Feuille de route V6.0](../../../docs/DEVELOPMENT_ROADMAP.md)
