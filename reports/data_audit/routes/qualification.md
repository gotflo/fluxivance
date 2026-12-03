# Sources routières de Saguenay

**Audit du 3 décembre 2026.** Les trois producteurs autorisent la réutilisation sous CC BY 4.0. La Ville et le MTMD fournissent chacun un instantané exploitable pour décrire les entraves publiées. La SAAQ fournit un historique régional agrégé dans cet audit. Les trois sources restent désactivées pour les prévisions.

| Source et territoire | Preuve locale | Décision pour Fluxivance |
| --- | --- | --- |
| SAAQ, Québec et région administrative 02 | 12 fichiers annuels téléchargés intégralement, 325 137 730 octets sur la passe validée, de 2011 à 2022 | Conserver les agrégats pour étudier un profil régional historique. Écarter les entrées locales ou en temps réel. |
| MTMD, réseau sous gestion ministérielle | 232 entités, dont 2 dont la localisation écrite identifie Saguenay | Instantané descriptif utilisable. Le périmètre d’agrégation, le fuseau et le suivi prospectif manquent pour F08. |
| Ville de Saguenay, chantiers 511 | 13 entités portant le code 94068 | Instantané descriptif utilisable. Vérifier fuseau, révisions et retraits pendant sept jours avant d’en tirer un signal prospectif. |

## Accès, licences et attribution

Le service public de lecture CKAN fournit les métadonnées et les liens directs. Les trois réponses JSON ont été reçues avec HTTP 200 le 3 décembre 2026 à 06 h 03 UTC. Les fiches indiquent chacune « Attribution (CC-BY 4.0) ». Une consultation web automatisée des trois pages HTML a rencontré un contrôle JavaScript, auquel aucune réponse n’a été soumise. L’API est un accès distinct explicitement prévu pour les développeurs. [Documentation de l’API](https://www.donneesquebec.ca/page-api/)

Conserver le titre, le producteur et le lien du jeu, la licence et la date de consultation. Indiquer les transformations, dont le filtrage et l’agrégation. La licence autorise la copie et l’adaptation, y compris commerciale, avec attribution et sans suggérer d’appui institutionnel. [Données Québec](https://www.donneesquebec.ca/licence/#cc-by) · [Creative Commons](https://creativecommons.org/licenses/by/4.0/deed.fr)

Les liens directs, la date de chaque GET, le type HTTP, les octets et l’empreinte SHA-256 intégrale se trouvent dans le [journal réseau](requests.jsonl). Les catalogues, les deux instantanés GeoJSON, les documents des producteurs et les pages de licence sont conservés dans [le répertoire de preuves locales](../../../data/audit/routes/). Les fichiers de collision annuels ont été traités en mémoire. Le livrable contient les effectifs agrégés et les empreintes des fichiers complètement reçus.

## Rapports d’accident

La Société de l’assurance automobile du Québec publie les millésimes 2011 à 2022 sur cette fiche. Le catalogue déclare la période du 1er janvier 2011 au 31 décembre 2022. Les fichiers effectivement reçus contiennent l’année, le mois, la catégorie semaine/fin de semaine et une tranche de quatre heures. Ces champs ne fournissent ni jour civil ni instant UTC. L’identifiant séquentiel a servi uniquement à contrôler les doublons. [Fiche SAAQ](https://www.donneesquebec.ca/recherche/dataset/rapports-d-accident) · [Dictionnaire, p. 2–3](https://www.donneesquebec.ca/recherche/dataset/8dd0ab9b-d45d-4526-9256-c598fbc4ff3a/resource/86cd3bcb-fe10-4ca5-992e-5bb80e5c534a/download/rapports-accident-documentation.pdf)

Les douze CSV comportent 25 colonnes, des virgules et une marque UTF-8 en tête. Le premier passage a échoué sur les tabulations que le producteur place avant certains noms de colonnes entre guillemets. Le parseur corrigé a relu intégralement les douze millésimes. Les SHA-256 des deux passages concordent. Sur 1 717 407 lignes, le contrôle a relevé 0 identifiant absent, 0 doublon d’identifiant au sein d’un millésime, 0 ligne de largeur incohérente et 0 année incompatible avec le fichier. La région manque sur 28 rapports provinciaux. [Contrôles par année et colonnes](saaq_years.json)

La sélection du code régional (02), présent dans le libellé, donne **81 280 rapports** pour Saguenay–Lac-Saint-Jean. Chacun des 144 mois comporte au moins un rapport. La tranche horaire est vide sur 3 309 d’entre eux. Le jeu comprend également 29 257 rapports régionaux de dommages matériels sous le seuil de rapportage, que le dictionnaire exclut du bilan officiel. Le dénominateur de 81 280 conserve ces rapports. [Profils par mois, tranche horaire et gravité](saaq_region.csv)

Le schéma reçu ne contient ni code municipal, ni coordonnées, ni hôpital. Les effectifs de Chicoutimi, Jonquière et La Baie sont donc **indéterminables**. Le dernier millésime reçu est 2022. Le catalogue décrit des révisions des années antérieures. Les dates de modification HTTP du fichier entier et des métadonnées ne datent pas la première disponibilité de chaque accident. Toute utilisation historique antérieure à la réception doit rester distincte de la validation prospective. [Métadonnées CKAN SAAQ](https://www.donneesquebec.ca/recherche/api/3/action/package_show?id=rapports-d-accident)

## Travaux routiers du MTMD

Le ministère des Transports et de la Mobilité durable fournit le réseau sous sa gestion via un service WFS. Le GET officiel a retourné 545 468 octets de GeoJSON UTF-8, 232 entités pour 232 annoncées et 232 identifiants d’entrave distincts. Les 232 géométries LineString vérifient les bornes de coordonnées et comportent au moins deux sommets. Le catalogue spécifie EPSG:4326. Les champs début, fin et mise à jour sont renseignés sur les 232 objets, sans décalage UTC. Aucun intervalle inversé. [Fiche MTMD](https://www.donneesquebec.ca/recherche/dataset/travaux-routiers) · [Schéma et contrôles](geo_quality.json)

Les débuts publiés vont du 19 décembre 2023 au 9 décembre 2026. Les fins vont du 3 décembre 2026 au 31 décembre 2029. Ces dates décrivent les plages des travaux présents dans le fichier au moment de la capture. La série des versions antérieures reste inconnue. Une recherche insensible à la casse dans le champ de localisation a trouvé un objet à Chicoutimi, un à La Baie et aucune mention de Jonquière. Les deux premiers commencent respectivement le 21 octobre et le 7 décembre 2026. La recherche toponymique ne permet pas d’établir une couverture exhaustive des trois secteurs. [Données et propriétés](../../../data/audit/routes/mtmd.geojson)

## Chantiers municipaux

Le GeoJSON UTF-8 de la Ville de Saguenay contient 19 828 octets. Les 13 identifiants sont renseignés et distincts. Les propriétés et les contours montrent 8 LineString et 5 MultiLineString. Les 13 géométries ont été contrôlées comme lignes ou ensembles de lignes avec coordonnées finies dans les bornes longitude/latitude. Les 13 débuts sont présents, 3 fins restent ouvertes et une description manque. Parmi les 10 intervalles fermés, aucun n’a une fin antérieure au début. Les dates sont dépourvues de décalage UTC. [Fiche municipale](https://www.donneesquebec.ca/recherche/dataset/sag_entrave_a_la_circulation) · [Contrôles](geo_quality.json)

| Libellé territorial fourni | Nombre d’objets |
| --- | ---: |
| Chicoutimi | 3 |
| Jonquière | 2 |
| La Baie | 6 |
| Shipshaw | 1 |
| Lac-Kénogami | 1 |

Les six objets de La Baie indiquent un début le 6 décembre 2026, postérieur à la capture. L’effectif décrit des entraves annoncées. Le dictionnaire du producteur énumère les trois arrondissements pilotes. Deux libellés supplémentaires figurent dans les valeurs réelles. Ils restent distincts jusqu’à validation d’une correspondance territoriale. Les débuts s’étendent du 11 juin au 6 décembre 2026 et les fins renseignées du 6 décembre 2026 au 31 mai 2027. Le catalogue annonce une fréquence horaire, sans mesurer les publications réellement reçues depuis sept jours. [Dictionnaire municipal](https://www.donneesquebec.ca/recherche/dataset/221d146e-f285-4eb4-9f47-09b4b36cc429/resource/8c20149c-70b5-40d3-975c-0afc31a2d8a2/download/sag_chantiers511_meta.pdf) · [Instantané](../../../data/audit/routes/saguenay_road.geojson)

## Disponibilité au cutoff et recette

Pour la version MTMD, une disponibilité locale est prouvée à 06:04:17.454571 UTC, et pour la Ville à 06:04:17.971643 UTC le 3 décembre 2026. Un événement planifié peut entrer dans un calcul ultérieur si la version était déjà connue au cutoff. Établir le fuseau des dates source, définir le traitement des fins ouvertes et distinguer publication, modification et retrait dans les captures suivantes. Un lien avec les hôpitaux nécessitera un périmètre géographique défini, versionné et validé. Aucune jointure hospitalière n’a été effectuée.

| Contrôle exécuté | Résultat |
| --- | --- |
| Trois réponses CKAN, licences et ressources directes | PASS |
| Lecture des douze fichiers SAAQ avec le premier parseur | FAIL, espaces de tabulation non pris en compte dans l’en-tête |
| Relecture après correction, largeurs, clés, années et agrégation | PASS |
| Lecture et contrôle géométrique des deux GeoJSON | PASS |
| Couverture actuelle de sept jours par captures successives et fuseau officiel des dates routières | NON EXÉCUTÉ pour le suivi, fuseau non confirmé |

Les [commandes d’audit](commandes.ps1), le [tableau de couverture](coverage.csv) et les [décisions du registre](registry_patch.json) complètent le dossier. Pour reproduire les téléchargements, utiliser une copie du projet afin de préserver les instantanés datés de cet audit.
