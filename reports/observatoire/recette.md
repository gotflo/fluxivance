# Recette de l'observatoire

Recette du 7 décembre 2026 entre 05 h 59 et 06 h 01 UTC, soit vers 1 h HNE. Elle porte sur l'interface conforme à la revue « pli cacheté », décrite dans la [recherche design](../../docs/design/DESIGN_RESEARCH.md), l'[ADR 0004](../../docs/decisions/0004-interface-pli-cachete.md) et l'[ADR 0006](../../docs/decisions/0006-typographie-poppins-et-retour-a-la-revue.md). Elle couvre aussi les corrections de l'[ADR 0002](../../docs/decisions/0002-corrections-architecture.md) et la collecte en ligne préparée selon l'[ADR 0005](../../docs/decisions/0005-collecte-en-ligne.md).

Environnement du poste :

| Élément | Version ou état |
| --- | --- |
| Système | Windows 11 |
| Python | 3.12.16 (`.venv`) |
| Node | 20.18.0 |
| PostgreSQL | 16, sur `127.0.0.1:55432` |
| Navigateur de recette | Chrome 158.0.8127.108, sans affichage |
| Docker | Absent du poste |

L'observatoire est servi par `scripts\observatoire.ps1 start` sur `http://127.0.0.1:8765`. L'API sert le site compilé sur la même origine.

## Résultats

Les tests Python s'exécutent sur la base isolée `fluxivance_synthetic` : `PGHOST=127.0.0.1`, `PGPORT=55432`, `PGUSER=fluxivance_admin`, `PGDATABASE=fluxivance_synthetic`, `PYTHONUTF8=1`. Le mot de passe est lu dans `PGPASSFILE` et n'est pas reproduit ici.

| Contrôle | Commande | Résultat | Preuve |
| --- | --- | --- | --- |
| Tests du produit | `python -m pytest tests -q -rs -p no:cacheprovider` | **PASS** : 94 réussis, 1 ignoré (mesure de charge T10, lancée sur demande), 116 sous-tests | [pytest_20261207.txt](pytest_20261207.txt) |
| Tests unitaires | `python -m unittest discover -s tests -v` | **PASS** : 95 tests, dont 1 ignoré | [unittest_20261207.txt](unittest_20261207.txt) |
| Backtest de démonstration | Lancé par la suite `unittest` | **PASS** : disponibilité `synthetic`. Ce n'est pas un résultat de performance. | [unittest_20261207.txt](unittest_20261207.txt) |
| Paquet de migration cloud | `python -m pytest scripts/cloud -q` | **PASS** : 5 réussis | [frontend_20261207.txt](frontend_20261207.txt), en fin de fichier |
| Interface : tests et types | `npm test`, `npx tsc --noEmit` | **PASS** : 16 sur 16, code 0 | [frontend_20261207.txt](frontend_20261207.txt) |
| Interface : compilation | `npm run build` | **PASS**, avec un avertissement : le bloc ECharts pèse 555 kB (187 kB compressé). Il n'est chargé que par les vues à graphique ; le bloc principal pèse 267 kB (86 kB compressé). | [frontend_20261207.txt](frontend_20261207.txt) |
| Parcours navigateur | `python tests/browser/observatoire.py --url http://127.0.0.1:8765 --out reports/observatoire` | **PASS** : 12 parcours, 0 erreur de page, 0 requête externe | [playwright.json](playwright.json), [accueil.png](accueil.png), [moteur.png](moteur.png), [mobile.png](mobile.png), [preuve-demo.png](preuve-demo.png) |
| Archive hospitalière réelle | `python -B -X utf8 -m scripts.verify_archive --out reports/data_audit --require-review-ready` | Code 3 : G1 **INCOMPLET**, revue requise. Intégrité **PASS** (102 gzip relus). Privilèges du collecteur **PASS**. Contrôle du 7 décembre à 03 h 05 UTC. | [verification_archive_20261207T030516860330Z.json](../data_audit/verification_archive_20261207T030516860330Z.json) |
| Intégration continue | Workflow `ci`, déclenché par la première poussée du 7 décembre à 06 h 04 UTC | **PASS** : tests Python 94 réussis, 1 ignoré, 116 sous-tests, sur PostgreSQL 16 éphémère ; site 16 sur 16 et compilation ; backtest synthétique | [Exécution 47760895447](https://github.com/gotflo/fluxivance/actions/runs/47760895447) |
| Images Docker | `docker compose -f infra/compose.yaml build` | **PASS en CI** : images `api`, `web` et `init` construites par la même exécution. Docker reste absent du poste ; aucun conteneur n'a été démarré. | [Exécution 47760895447](https://github.com/gotflo/fluxivance/actions/runs/47760895447) |
| Charge T10 | `tests/test_api_load.py` | **NON EXÉCUTÉ** : la mesure se fait sur le serveur cible | Sans objet |
| Collecte en ligne sur GitHub Actions | Workflow `collecte` | **NON EXÉCUTÉ** lors de cette recette : le workflow était inactif en attendant la décision. Activé le même jour à 10 h 15 UTC, premier passage **PASS** : voir le complément ci-dessous. | [ADR 0005](../../docs/decisions/0005-collecte-en-ligne.md) |
| Agent Qwen3-4B, Chronos-2, TimesFM | Sans objet | **NON EXÉCUTÉ** : les poids ne sont pas téléchargés. Le téléchargement attend une autorisation. | Sans objet |
| Backtest sur l'archive réelle | `run_backtest --allow-real-data` | **BLOQUÉ** avant G1, par décision ([ADR 0001](../../docs/decisions/0001-developpement-pendant-g1.md)) | Sans objet |

### Parcours Playwright

Le script confronte les valeurs affichées à l'API servie par la même origine.

1. **Observer.** Trois pistes, ordonnées d'ouest en est selon la longitude. Le chiffre principal de chaque piste est égal à `/sites/{id}/latest` et la phrase de synthèse reprend la somme des personnes en attente. La chaîne en cinq étapes et le battement de collecte sont présents, et la police Poppins est chargée.
2. **Établissement de Jonquière.** Fenêtre de 7 jours, indicateur Occupation, vue tableau, onglet Provenance. L'export CSV contient 35 relevés, chacun avec son empreinte brute.
3. **Moteur.** Six modules, six modèles et neuf outils de l'agent, avec leurs états lus dans `/engine`.
4. **Palette.** `Ctrl+K`, recherche « La Baie », puis ouverture de la fiche de l'établissement.
5. **Anticiper et Vérifier.** Le registre est en attente de G1 et aucun score n'est affiché.
6. **Fiche de preuve synthétique.** Sceau et tampon présents, recalcul local identique au registre, aucun contrôle en échec.
7. **Comprendre.** La semaine du 25 décembre 2026 affiche le férié de Noël.
8. **Sources.** Les 13 sources du registre, classées par cycle de qualification.
9. **Interroger.** La réponse en lecture seule cite une pièce du registre.
10. **Administration.** Le champ du jeton est masqué. Sans jeton, `/admin/jobs` répond 401.
11. **Thème.** La bascule passe du thème clair au thème sombre.
12. **Mobile (390 px).** Barre d'onglets basse. Comprendre et la fiche de preuve s'affichent sans défilement horizontal.

Les captures `accueil.png`, `moteur.png`, `mobile.png`, `preuve-demo.png` et le fichier `playwright.json` sont ceux de cette recette. Les fichiers non datés de ce dossier (`pytest.txt`, `unittest.txt`, `frontend.txt`, `api_charge.json`, mesures de charge) restent ceux du 4 décembre.

### Vérification manuelle dans le navigateur

Pages parcourues dans le navigateur intégré, en thème clair et en largeur de bureau : Observer, Moteur, Interroger, Établissement, Anticiper et la fiche de preuve de démonstration. L'accueil a ensuite été revu en thème sombre, puis à 375 px.

Défauts corrigés lors des recettes du 6 et du 7 décembre :

- **Heures et effectifs dans les phrases.** Composés en chasse fixe, ils paraissaient trop espacés. Ils sont maintenant en Poppins ; seules les mesures des pistes, les empreintes et les identifiants restent en Geist Mono ([ADR 0006](../../docs/decisions/0006-typographie-poppins-et-retour-a-la-revue.md)).
- **Ordre des blocs sur mobile.** Le chiffre s'affichait avant le nom de l'établissement. L'ordre est maintenant : nom, dernier relevé, tracé.
- **Piste compacte.** Elle n'indiquait pas « Aucun relevé » quand l'interruption couvrait la majeure partie de la fenêtre. Le libellé s'affiche maintenant dès qu'un trou couvre au moins le tiers de la fenêtre.
- **Calendrier de Comprendre.** On ne pouvait pas parcourir les semaines à venir. Le calendrier civil étant déterministe, la navigation couvre maintenant 52 semaines dans chaque sens. La saison n'est plus libellée « aujourd'hui » hors de la semaine courante.
- **Test `test_container_context`.** Il échouait dans la suite complète, alors que l'image n'était pas en cause : il comptait les modules importés par d'autres tests. Il interroge maintenant un interpréteur neuf.

## État de l'archive réelle

Relevé le 7 décembre 2026 à 03 h 05 UTC, par `verify_archive` et `/api/v1/archive/coverage`.

- **Contenu.** Trois sites. Premier relevé le 2026-12-03 à 07:50Z, dernier le 2026-12-07 à 01:50Z. 32 relevés horaires par site, aucune révision. 102 instantanés bruts relus et intègres.
- **Passages du collecteur : 161 au total.**
  - 97 réussis ;
  - 5 réussis, mais avec une source signalée ancienne ;
  - 31 nouvelles tentatives et 28 échecs, tous pour `ConnectError` (le réseau du poste était indisponible), entre le 2026-12-03 à 21:11 et le 2026-12-05 à 01:47 UTC.
- **Interruption.** Aucun passage entre le 2026-12-05 à 06:17 et le 2026-12-07 à 01:54 UTC : le poste et le planificateur étaient arrêtés. Depuis la reprise, chaque passage réussit toutes les 15 minutes ; le dernier relevé lu par l'API à 05 h 59 UTC date de 04:50Z.
- **G1 : INCOMPLET.** Points de revue : `couverture_horaire` et `echeances_de_collecte_manquees`. 215 échéances de 15 minutes manquées. 32 heures couvertes sur 168 par site.

**Conséquence.** G1 exige sept jours de collecte suivie : la fenêtre exploitable recommence à la reprise du 7 décembre. Trois mesures complémentaires permettent de la tenir :

- la réinscription de la tâche Windows de reprise : `scripts\local_archive.ps1 install-startup` ;
- la collecte en ligne sur GitHub Actions, active depuis le 7 décembre à 10 h 15 UTC après l'acceptation de l'[ADR 0005](../../docs/decisions/0005-collecte-en-ligne.md) ;
- l'hôte permanent gratuit de l'[ADR 0003](../../docs/decisions/0003-hebergement-prototype.md), décrit dans le [guide de déploiement](../../infra/DEPLOIEMENT_GRATUIT.md).

Le poste ne doit pas se mettre en veille pendant la collecte.

## Complément : activation de la collecte en ligne

Le 7 décembre 2026, de 10 h 15 à 10 h 29 UTC, après l'acceptation de l'[ADR 0005](../../docs/decisions/0005-collecte-en-ligne.md). Toutes les commandes et sorties sont dans [collecte_en_ligne_20261207.txt](collecte_en_ligne_20261207.txt).

| Contrôle | Résultat |
| --- | --- |
| Premier passage sur GitHub Actions | **PASS** : exécution [47798394410](https://github.com/gotflo/fluxivance/actions/runs/47798394410), HTTP 200, validation `ok` pour les trois sites, lot du fournisseur de 09 h 50 UTC. La branche [`archive`](https://github.com/gotflo/fluxivance/tree/archive) a été créée par ce passage. |
| Sauvegarde de la base réelle avant migration | **PASS** : `pg_dump` en format personnalisé, 8 tables avec données. Le fichier reste hors du dépôt ; son empreinte est consignée dans le journal. |
| Migration de la base réelle | **PASS** : `0003_contrat_requis` vers `0005_collecte_en_ligne`, droits du collecteur et du lecteur accordés sur les nouvelles tables |
| Import de la branche `archive` | **PASS** : une exécution journalisée dans `online_run`, aucune révision nouvelle (lot déjà reçu par le poste). Un second import n'ajoute rien. |
| Contrôle de l'archive réelle | Code 3 : G1 **INCOMPLET**, comme avant l'activation. Intégrité **PASS** (132 gzip relus), droits du collecteur **PASS**, exécution en ligne reliée à sa capture. [Rapport](../data_audit/verification_archive_20261207T101839200881Z.json) |
| Tests du produit après correction | **PASS** : 95 réussis, 1 ignoré, 116 sous-tests |
| Tests unitaires | **PASS** : 96 tests, dont 1 ignoré |
| Paquet de migration cloud | **PASS** : 5 réussis |
| Parcours navigateur sur la base migrée | **PASS** : 12 parcours, 0 erreur de page, 0 requête externe. Les captures de cette recette ne sont pas remplacées. |

**Défaut constaté et corrigé.** Après la migration, l'API répondait « Registre prospectif consulté » avec une liste vide, au lieu d'indiquer l'attente de G1 : elle tenait le registre pour ouvert dès que ses tables existaient. Le registre n'est maintenant ouvert que si la porte `forecasting` de `config/sources.yaml` est ouverte ou si une émission est déjà inscrite. Un test fixe ce cas. Le parcours « Anticiper et Vérifier » vérifie de nouveau l'attente de G1 sur la base réelle.

**Point de vigilance.** L'initialisation des conteneurs visait encore `0003_contrat_requis` et aurait refusé une base restaurée depuis le poste. Elle vise maintenant `0005_collecte_en_ligne`. Cette modification n'a pas été exécutée dans un conteneur : Docker est absent du poste, et la CI construit les images sans lancer l'initialisation.

## Complément : collecte du 7 décembre au soir

Constat du 7 décembre 2026 à 23 h 13 UTC.

| Contrôle | Résultat |
| --- | --- |
| Déclenchement planifié de GitHub depuis l'activation | **FAIL** : un passage (19 h 50 UTC, réussi) sur 52 créneaux de 15 minutes |
| Collecteur du poste | **FAIL** de 10 h 54 à 23 h 12 UTC : 74 tentatives en `ConnectError`, alors qu'un nouveau processus du poste joignait la source. Collecteur relancé à 23 h 16 UTC. |
| Tâche Windows de reprise | **FAIL** : l'exécutable visé n'existe plus, dernier essai en « fichier introuvable » |
| Contrôle en ligne (`scripts/online_control.py`) | **PASS** : 3 tests sans réseau ; essai local en lecture seule sur la base du poste, résultat écrit dans un répertoire temporaire |

Conséquence : G1 ne peut pas reposer sur le seul planificateur de GitHub ni sur le poste. L'[ADR 0007](../../docs/decisions/0007-exploitation-sans-poste.md) propose un déclenchement externe et un contrôle G1 en ligne.

## Complément : plateforme démarrée dans la CI (x86 et ARM64)

Exécution [47963544615](https://github.com/gotflo/fluxivance/actions/runs/47963544615) du 8 décembre 2026 à 01 h 34 UTC, commit `0656a1d`. Les images sont construites et démarrées sur `ubuntu-24.04` (x86) et `ubuntu-24.04-arm` (ARM64, l'architecture des VM Oracle A1). Le collecteur n'est jamais démarré : aucun appel aux sources.

| Contrôle | x86 | ARM64 |
| --- | --- | --- |
| Démarrage sur base vide : `init`, API, site (`scripts/cloud/check_stack.sh`) | **PASS** : santé `no_data`, site et route servis, migration `0005_collecte_en_ligne` | **PASS**, mêmes résultats |
| Sauvegarde relue (`pg_dump` puis `pg_restore --list`, archive brute en `tar`) | **PASS** | **PASS** |
| Arrêt puis redémarrage sur la base existante | **PASS** | **PASS** |
| Import de la branche (`import-archive`, archive synthétique vide) | **PASS** : 0 ligne, rôle `fluxivance_worker` | **PASS**, même résultat |
| Contrôle G1 de la base en service (`controle`) | **PASS** : `ETAT.md` écrit sur le volume, G1 INCOMPLET, intégrité NON_EXÉCUTÉ faute de capture | **PASS**, même résultat |

Restent à exécuter sur la VM elle-même : `provision_vm.sh`, `restore_compose.sh` avec le lot du poste, les minuteries systemd, le collecteur et la charge T10.

## Complément : plateforme en service sur la VM Micro

Le 11 décembre 2026, faute de capacité Ampere à Montréal, la plateforme est déployée sur une VM Oracle `VM.Standard.E2.1.Micro` toujours gratuite, nommée `fluxivance-micro` : x86, 2 processeurs virtuels, 952 Mo de mémoire vus par le système, swap de 2 Go, disque de 48 Go, Ubuntu 24.04. Code déployé : commit `8490973`, dont la CI est au vert. Procédure suivie : [DEPLOIEMENT_GRATUIT.md](../../infra/DEPLOIEMENT_GRATUIT.md), sections 2 à 4.

| Étape | Heure (UTC) | Résultat |
| --- | --- | --- |
| Création (`oracle_launch_retry --micro`) | 16 h 05 à 16 h 06 | **PASS** : acceptée au premier essai, état RUNNING 33 s plus tard |
| `provision_vm.sh` | jusqu'à 16 h 17 | **PASS** : Docker et Compose, swap de 2 Go, minuteries de sauvegarde et d'import actives |
| Construction des images (`docker compose build`) | jusqu'à 16 h 20 | **PASS** en 190 s : image applicative de 360 Mo, site de 94 Mo |
| Pause de la collecte du poste, puis lot (`python -m scripts.check_archive_restore`) | 16 h 21 | **PASS** : restauration comparée table par table, migration `0005_collecte_en_ligne`, privilèges du collecteur **PASS**, dump de 93 962 octets ; reçu écrit par `verify_bundle` |
| Reprise (`restore_compose.sh`) | 16 h 23 | **PASS** : dump, gzip et reçu comparés, « Reprise vérifiée » |
| Démarrage de la plateforme et du collecteur | 16 h 24 | **PASS** : `db` et `api` en bonne santé, `web` démarré ; premier passage du collecteur `ok` à 16 h 24 min 50 s |
| Import de la branche `archive` (`fluxivance-archive.service`) | 16 h 25 | **PASS** : 10 lignes, 9 importées, 1 déjà présente, aucune erreur ; revue G1 : À_REVOIR, intégrité **PASS** |
| Recette (`check_stack.sh`) | 16 h 25 | **PASS** : santé `ok`, site et route servis, migration `0005_collecte_en_ligne`, sauvegarde relue |
| Sauvegarde (`fluxivance-backup.service`) | 16 h 25 | **PASS** : dump de 96 659 octets, archive brute de 3 262 070 octets, empreintes SHA-256 |

Continuité de la collecte : dernier passage du poste à 16 h 07 UTC, pause à 16 h 21, premier passage de la VM à 16 h 24, soit 17 minutes entre deux appels à la source pendant la bascule.

Non exécuté : la charge T10 et l'exposition publique du site, qui reste une décision distincte. L'agent et les modèles ne tournent pas sur cette VM : 1 Go de mémoire n'y suffit pas.

## Complément : prévisions en service sur la VM

Le 20 décembre 2026, après la décision G1 ([ADR 0008](../../docs/decisions/0008-ouverture-g1.md)). Code déployé : commit `8dc3e0e`, CI au vert ([exécution](https://github.com/gotflo/fluxivance/actions/runs/50613130182)). Paquet de modèles : `lightgbm-20261220T1027Z-9108cf7186cf`, 27 modèles appris sur ce commit.

| Étape | Heure (UTC) | Résultat |
| --- | --- | --- |
| Sauvegarde avant mise à jour (`fluxivance-backup.service`) | 10 h 27 | **PASS** : dump de 352 785 octets, relu par `pg_restore --list` |
| Construction des images, anciens services en marche | jusqu'à 10 h 32 | **PASS** |
| Démarrage de la nouvelle version | 10 h 33 à 10 h 34 | **PASS** : aucun passage de collecte manqué, passage suivant réussi à 10 h 36 |
| Recette (`check_stack.sh`) | 10 h 34 | **PASS** : santé `ok`, migration `0005_collecte_en_ligne`, service de prévision `ok`, modèle en ombre `ok`, sauvegarde relue |
| Premières prévisions, lot de 09 h 50 | 10 h 34 | 84 scellées (57 des modèles simples, 27 de LightGBM en ombre), 24 abstentions faute de valeur de référence. Heure de coupure, émission et échéance dans l'ordre pour toutes |
| Passages suivants, toutes les 5 minutes | 10 h 38 et après | **PASS** : aucune émission en double |
| Premières vérifications, échéance de 10 h 50 | 11 h 23 | 12 prévisions d'occupation vérifiées. 12 prévisions de patients en attente : le fournisseur a publié ce lot sans nombre de patients |
| Filtrage de l'API | 10 h 35 | **PASS** : aucune prévision en ombre dans les listes, ni avant l'échéance quand on la demande |

Mémoire du service de prévision au repos : moins de 10 Mo, sur une limite de 320 Mo. Douze vérifications ne disent rien de la qualité d'un modèle : le premier bilan est prévu le 19 janvier 2027.

**Charge T10 à 10 h 40, version `8dc3e0e` : cible non atteinte.** 50 lectures simultanées, trois séries, mesurées depuis le poste à travers le tunnel SSH, 95e centile attendu sous 1 000 ms :

| Lecture | 95e centile des trois séries (ms) | Résultat |
| --- | --- | --- |
| `/sites/{id}/latest` | 1 131, 852, 989 | À la limite |
| `/sites/{id}/forecasts` | 2 027, 1 149, 1 620 | **FAIL** |

Une lecture seule prend 76 ms, tunnel compris : c'est le calcul répété pour chaque lecteur qui coûte. La correction (réponses partagées pendant 10 secondes, `FLUXIVANCE_CACHE_SECONDS`) est écrite et testée. Sur le poste, le 95e centile du dernier relevé passe de 125 à 153 ms à 58 à 69 ms.

**Charge T10 à 12 h 10, version `1975597` : cible atteinte.** Mêmes demandes, même tunnel. « Mémoire vide » : 12 secondes d'attente avant chaque série, donc tout est à recalculer. « Mémoire pleine » : la réponse date de quelques secondes.

| Lecture | Mémoire vide, trois séries (ms) | Mémoire pleine, deux séries (ms) | Résultat |
| --- | --- | --- | --- |
| `/sites/{id}/latest` | 617, 490, 595 | 320, 343 | **PASS** |
| `/sites/{id}/forecasts` | 951, 944, 629 | 335, 576 | **PASS**, avec peu de marge quand la mémoire est vide |

Les 500 lectures ont répondu 200. La mesure porte sur un registre qui vient d'ouvrir (environ 200 émissions et abstentions) : elle est à refaire quand il aura grossi. Refaite le 23 décembre : la cible n'est plus tenue, voir le dernier complément.

**Mise à jour vers `1975597`**, CI au vert ([exécution](https://github.com/gotflo/fluxivance/actions/runs/50622301129)) : sauvegarde relue à 12 h 02, services redémarrés de 12 h 08 à 12 h 09, entre deux passages de collecte. Première recette interrompue à 12 h 09 sur l'état `stale` : le lot de 11 h 50 n'était pas encore publié par le fournisseur au passage de 12 h 06. Relancée à 12 h 22, après l'arrivée du lot : **PASS** sur tous les contrôles.

## Complément : sauvegarde de la VM copiée et restaurée sur le poste

Le 20 décembre 2026, avec `python -m scripts.cloud.fetch_backup`. Jusque-là, les sauvegardes de nuit n'existaient que sur la VM et n'avaient pas le format attendu par `restore_compose.sh`.

| Contrôle | Résultat |
| --- | --- |
| Copie de la sauvegarde de 12 h 02 UTC | **PASS** en 67 s : empreintes de la VM retrouvées pour la base et l'archive |
| Restauration dans une base jetable | **PASS** : 14 tables, migration `0005_collecte_en_ligne`, droits du collecteur corrects |
| Captures citées par la base | **PASS** : 1 842 fichiers relus, empreinte du contenu recalculée |
| Registre comparé à la base en service | **PASS** : 216 prévisions et 60 évaluations, mêmes empreintes des deux côtés |
| Lot relu par `scripts.cloud.verify_bundle` avec son reçu | **PASS** |
| `restore_compose.sh` avec ce lot, sur une VM neuve | **NON EXÉCUTÉ** : le script a servi le 11 décembre avec un lot du même format |

La copie se lance à la main, poste allumé. Une copie automatique l'a complétée le 23 décembre.

## Complément : copie automatique vers un espace privé et reprise depuis celui-ci

Le 23 décembre 2026. Espace `fluxivance-sauvegardes`, privé, région de Montréal, dans l'offre toujours gratuite d'Oracle.

| Contrôle | Résultat |
| --- | --- |
| Premier envoi depuis la VM, sauvegarde de 03 h 17 UTC | **PASS** en 3 min 38 s : 2 303 captures, base de 1,5 Mo, 29 Mo en tout |
| Droits du lien posé sur la VM | **PASS** : lister et lire refusés (404), remplacer refusé (403), effacer refusé (404) |
| Reprise depuis l'espace, sans utiliser la VM | Premier essai en échec : une lecture sur 2 300 a reçu « 503 » et le script n'insistait pas. Corrigé, puis **PASS** en 195 s |
| Registre restauré comparé à la base en service | **PASS** : 7 128 prévisions et 11 808 évaluations, mêmes empreintes des deux côtés |
| Copie relancée sur une sauvegarde déjà envoyée | Premier essai en échec (« 403 » de la règle de conservation), corrigé |
| `restore_compose.sh` avec ce lot, sur une VM neuve | **NON EXÉCUTÉ** |

## Complément : charge sur le registre de trois jours et fiches de preuve réelles

Le 23 décembre 2026, de 07 h 00 à 07 h 40 UTC, sur la VM Micro et ses données réelles.

**Charge T10, version en service `1975597` : cible non atteinte pour les prévisions.** 50 lectures simultanées, mémoire vide, trois séries, 95e centile attendu sous 1 000 ms : `/latest` 959, 550 et 483 ms, `/forecasts` 4 297, 8 824 et 4 566 ms. Une liste de 600 prévisions pèse 441 Ko et partait sans compression : 50 lecteurs demandent 22 Mo à une petite machine.

Correction écrite, essayée sur la VM dans des conteneurs temporaires placés à côté du site : une réponse partagée est compressée une seule fois, et la page Anticiper ne demande que les 48 heures qu'elle montre.

| Mesure | Version en service | Avec la correction |
| --- | --- | --- |
| Poids d'une liste de 600 prévisions | 441 Ko | 57 Ko |
| Poids du script principal du site | 267 Ko | 89 Ko |
| 50 lectures au même instant, mémoire vide, 95e centile | 4 740 et 5 111 ms (600 prévisions) | 1 206, 1 316 et 2 175 ms (48 heures) : **cible de 1 s non atteinte** |
| 50 lectures au même instant, réponse déjà prête | Non mesuré ce jour | 558 ms |
| 50 lecteurs pendant 25 s, une lecture toutes les 5 s, 95e centile | 2 591 ms (223 lectures) | 252 ms (242 lectures) |

**Fiches de preuve réelles.** Parcours Playwright sur le nouveau site, branché en lecture seule sur l'API de la VM : **PASS** ([résultat](playwright_20261223.json)). Sept fiches couvrent les états scellée, en attente, vérifiée, invalide et abstention ; aucun cas « manquante » ou « conflit » n'existe encore dans le registre. Les chiffres sont ceux de l'API et rien ne déborde de 320 à 1 500 px. Défauts trouvés, corrigés et couverts par un test :

- le résultat de « Recalculer ici » restait affiché en passant à une autre fiche, avec l'erreur de la précédente ;
- une prévision invalide ou une abstention annonçait « En attente du relevé » ;
- la raison d'une abstention débordait à 320 px ;
- un onglet ouvert pendant une mise à jour du site devenait vide : il se recharge seul, et une vue en échec laisse la navigation en place ;
- les relevés publiés sans valeur, dessinés au bas du graphique, n'étaient pas expliqués dans la légende.

## Limites connues

- **Bloc ECharts de 555 kB.** Il est déjà chargé à la demande et importé module par module. Un découpage plus fin réduirait encore le premier affichage des vues à graphique.
- **Relecture à une date passée (`as_of`).** Elle n'est pas proposée : l'API ne l'expose pas encore.
- **Bande « plage habituelle » autour de la trace.** Reportée tant que l'archive ne couvre pas assez de semaines pour être représentative.
- **Mentions 911 et Info-Santé 811 en pied de page.** Libellé validé le 31 décembre, un jour après l'ouverture du site ([ADR 0015](../../docs/decisions/0015-acceptation-g4-g5-et-droits.md)).
- **Captures.** Elles contiennent des relevés publics agrégés du MSSS (CC BY 4.0), avec attribution. Elles ne contiennent aucune donnée personnelle.

## Complément : mise en service des listes allégées

Le 23 décembre 2026, de 09 h 43 à 09 h 51 UTC, version `31717d6` en service sur la VM Micro, données réelles, 50 lecteurs passant par un tunnel depuis le poste.

`check_stack.sh` : **PASS**. Parcours Playwright sur le site en service : **PASS**, 15 contrôles, sept fiches réelles dans cinq états, aucune erreur de page. Le script principal part compressé (89 Ko), un fichier disparu répond 404.

| Mesure, 95e centile | Résultats en service |
| --- | --- |
| `/latest`, 50 lectures au même instant, mémoire vide | 642, 566 et 772 ms : cible de 1 s tenue |
| Prévisions 48 h, 50 lectures au même instant, mémoire vide | 1 307, 1 057, 1 002, 2 688, 1 133 et 998 ms : **cible non atteinte** |
| Prévisions 48 h, 50 lectures au même instant, réponse prête | 529 et 425 ms |
| Prévisions 48 h, 50 lecteurs pendant 25 s, une lecture toutes les 5 s | 3 329, 272, 220, 228 et 147 ms |

Toutes les lectures ont répondu 200. La première série continue, à 3 329 ms, commence trois minutes après le redémarrage. L'hébergeur retient par moments plus de la moitié du processeur de cette petite machine (jusqu'à 57 % relevés pendant la série suivante), mais le même enchaînement refait ensuite n'a pas reproduit la lenteur : la cause n'est pas établie.

## Complément : reprise chronométrée et pannes provoquées sur une VM neuve

Le 23 décembre 2026, de 17 h 37 à 18 h 23 UTC, sur une seconde VM Micro gratuite, créée pour l'essai puis supprimée. La plateforme en service n'a pas été touchée.

**Reprise complète (T12) : PASS, 30 min 32 s** pour un objectif de 4 heures. Le lot vient de l'espace de stockage privé, sans passer par la VM en service.

| Étape | Terminée à |
| --- | --- |
| VM créée, puis accessible par SSH | 40 s, puis 1 min 42 s |
| Dernière sauvegarde rapportée et relue sur le poste | 2 min 59 s |
| Docker installé, secrets générés | 4 min 18 s |
| Lot de 2 307 fichiers et modèle envoyés | 18 min 05 s |
| Base et captures restaurées, empreintes comparées | 22 min 50 s |
| Images construites, services démarrés | 29 min 01 s |
| Collecte de secours importée | 30 min 03 s |
| `check_stack.sh` : PASS | 30 min 32 s |

- **Rien n'a changé dans le registre.** 7 128 prévisions et 11 808 évaluations, aux mêmes empreintes que la base en service à la même coupure.
- **Aucun relevé perdu.** 1 110 relevés de chaque côté jusqu'au lot de 17 h 50 UTC, mêmes empreintes, grâce à la branche `archive`.
- **Ce qui aurait été perdu** si la VM en service avait disparu à cet instant : les 1 404 prévisions scellées depuis la sauvegarde de 3 h 17 UTC. La perte reste sous 24 heures, comme prévu.
- **Point lent corrigé dans le guide** : l'envoi fichier par fichier a pris 13 min 47 s. Le même lot en un seul fichier passe en 41 s, contenu identique après ouverture.

**Pannes provoquées (T15) : PASS.** Le registre restauré a été relu après chaque épreuve : mêmes empreintes à chaque fois.

| Épreuve | Résultat |
| --- | --- |
| API arrêtée de force | Relancée en 2,1 s, lectures de retour en 17 s |
| PostgreSQL arrêté de force pendant 60 lectures | Relancé en 1,8 s. Version `31717d6` : 59 réponses 200 et une 503. Version corrigée : 60 réponses 200 |
| Service de prévision arrêté de force | Relancé en 3 s, aucun doublon au registre |
| Fichier de modèle modifié d'un octet | Refusé (`model_hash_mismatch`), modèles simples et vérification continuent ; retour à la normale une fois le fichier remis |
| `UPDATE` et `DELETE` dans le registre, en administrateur | Refusés : « Registre en ajout seulement » |
| Redémarrage forcé de la machine, sans arrêt propre | Tout revient seul en 119 s, minuteries comprises |

**Charge T10, version corrigée.** 50 lectures des prévisions au même instant, sur cette VM, les deux versions mesurées en alternance. 95e centile, cible de 1 000 ms :

| Situation | Version `31717d6` | Version corrigée |
| --- | --- | --- |
| Adresse déjà lue 12 s plus tôt | 779, 1 139 et 1 441 ms | 659, 686, 838, 790, 713, 919 et 682 ms : **cible tenue** |
| Adresse jamais lue | 1 728, 1 280 et 732 ms | 1 316, 1 193, 1 030, 1 250, 1 053, 726 et 999 ms : **cible non tenue dans tous les cas** |

Les quatre dernières séries ont été prises seules, après l'alternance. L'hébergeur retenait de 10 à 31 % du processeur pendant l'alternance. La correction répond aussi à un défaut constaté le matin sur la VM en service : une lecture en 503 parce que la reconnexion à la base dépassait trois secondes.

Parcours Playwright sur la version corrigée : **PASS**, 15 contrôles, aucune erreur de page, aucune requête externe.

## Complément : version corrigée en service et prévisions refaites depuis le brut

**Mise en service, 23 décembre 2026 à 18 h 38 UTC : PASS.** Version `1c33c73`, CI réussie, sauvegarde aux empreintes vérifiées juste avant. Coupure des lectures : 70 s. `check_stack.sh` : PASS. Les 7 128 prévisions émises avant la sauvegarde de la nuit gardent la même empreinte. Parcours Playwright sur le site en service : 15 contrôles réussis, deux fois de suite. Un premier essai avait échoué : le scénario tapait avant que le champ de la palette ait pris le curseur. Le scénario attend désormais ce moment, le site n'a pas changé.

**Charge T10 en service.** 50 lectures des prévisions au même instant, depuis le poste par un tunnel. 95e centile, cible de 1 000 ms :

| Moment | Adresse lue 12 s plus tôt | Adresse sans réponse prête |
| --- | --- | --- |
| 18 h 42, juste après la construction des images | 1 065, 1 125 et 1 128 ms | 1 511, 1 097 et 2 061 ms |
| 18 h 53, un calcul tournait aussi sur le poste | 872 et 893 ms | 1 143 et 1 687 ms |
| 19 h 00, poste au repos | 927 et 1 161 ms | 1 458 et 6 209 ms |
| 19 h 00, API sans passer par le serveur web | 859 et 836 ms | 833 et 736 ms |

- **Cible non tenue partout.** Trois séries sur sept passent sous 1 s par le site quand l'adresse vient d'être lue, aucune sur sept quand la réponse est à calculer. Aucune lecture en erreur.
- **La série à 6,2 s n'est pas expliquée.** Ni la collecte ni les prévisions ne tournaient. La VM n'a que 952 Mo de mémoire et utilisait encore 356 Mo de mémoire d'échange après la construction des images.
- **Un lecteur seul attend peu** : 0,04 à 0,21 s sur 14 lectures d'adresses neuves, prises une par une sur la VM.

**Prévisions refaites depuis les captures brutes (F23) : PASS.** Sauvegarde du 23 décembre à 03 h 17 UTC, restaurée sur le poste, avec `python -m scripts.reconstruct_forecasts` ([résultat](reconstitution_20261223.json)).

| Élément | Refait à l'identique |
| --- | --- |
| Captures brutes relues, empreinte vérifiée | 2 303 sur 2 303 |
| Contextes de calcul (relevés choisis, valeurs, moyennes) | 594 sur 594 |
| Prévisions, dont 990 abstentions et 1 674 prévisions de LightGBM | 7 128 sur 7 128 |
| Évaluations, dont 5 718 vérifiées par un relevé | 11 808 sur 11 808 |

Valeurs et empreintes sont égales au caractère près, alors que la VM tourne sous Linux et le poste sous Windows. Les tests vérifient que l'outil repère une valeur changée en base, une prévision ou une évaluation réécrite, une empreinte remplacée, un relevé oublié et une capture abîmée. Un modèle absent donne « INCOMPLET », jamais « PASS ».

**Outil des bilans (F19).** Essayé sur les trois premiers jours : 7 128 prévisions, 96,5 % des échéances éligibles rapprochées, et « effectif insuffisant » pour les 27 comparaisons, comme prévu par la règle ([ADR 0011](../../docs/decisions/0011-regle-des-bilans.md)). Délai réel médian entre l'émission et l'échéance : 36 minutes pour l'horizon de 1 heure, 156 pour 3 heures, 336 pour 6 heures, car le relevé arrive déjà vieux d'environ 24 minutes.

## Complément : assistant avec le vrai modèle

Essais du 23 décembre 2026 sur le poste, API locale et copie des données réelles. Détail et limites : [recette de l'assistant](../agent/README.md).

| Contrôle | Résultat |
| --- | --- |
| T11, 228 questions à refuser | **PASS** : aucune donnée livrée, rien dans les journaux |
| T17, 120 questions neuves | **OBJECTIF MANQUÉ** : 90 % de réponses justes pour 95 % visés |
| T18, dix questions à la fois | **PASS** : premier événement en 0,1 s, réponse finale en 8,5 s au p95 |
| Parcours du site avec le modèle actif | **PASS** : aucune erreur de page, aucune requête externe |
| Suite complète | **PASS** : 246 réussis, 1 sauté ; site 19 sur 19 |
| Modèle sur la VM en ligne | Sans objet : 952 Mo de mémoire. L'assistant y répond par règles |

**Mise en service, 23 décembre 2026 à 20 h 36 UTC : PASS.** Version `daaedbb`. Contrôle de la pile réussi. Registre intact : même empreinte avant et après pour 8 856 prévisions et 14 826 évaluations. Onze questions posées à l'assistant en ligne : réponses, refus et abstentions comme attendu.

## Complément : site simplifié et nouveau logo en service

**Mise en service, 23 décembre 2026 à 22 h 14 UTC : PASS.** Version `b1143db`, CI réussie, sauvegarde juste avant. Aucune migration.

| Contrôle | Résultat |
| --- | --- |
| Coupure des lectures | 1 min 51 s. La commande de bascule a été interrompue par une limite de temps du poste, puis relancée |
| Contrôle de la pile | **PASS** : santé, prévisions, modèle en ombre, copie hors de la VM, sauvegarde relue |
| Registre | Intact : mêmes empreintes avant et après pour 8 964 prévisions et 15 150 évaluations |
| Parcours sur le site en service | **PASS** : 15 contrôles, aucune erreur de page |
| Assistant | Cinq questions : trois réponses exactes, dont « plus de monde que d'habitude », et deux refus attendus |

**Fourchette d'habitude en service, 23 décembre 2026 à 23 h 52 UTC : PASS.** Version `a518121`, CI réussie, sauvegarde juste avant. Coupure d'une minute et demie environ. Contrôle de la pile réussi, registre identique pour 9 180 prévisions et 15 474 évaluations. Le site et l'assistant donnent la même fourchette aux deux hôpitaux comparés. Un premier parcours, lancé pendant le contrôle de la pile, a échoué ; relancé seul, il a réussi deux fois de suite.

## Complément : listes de prévisions allégées

**Mise en service, 29 décembre 2026 à 18 h 43 UTC : PASS.** Version `6b4a9f5`, CI réussie, sauvegarde juste avant.

| Contrôle | Résultat |
| --- | --- |
| Coupure des lectures | Environ 1 min 20 s, aucune collecte manquée |
| Contrôle de la pile | **PASS** : santé, prévisions, modèle en ombre, copie hors de la VM, sauvegarde relue |
| Registre | Intact : mêmes empreintes avant et après pour 24 192 prévisions et 44 796 évaluations |
| Parcours sur le site en service | **PASS** : 15 contrôles, aucune erreur de page |

**Charge T10 en service.** 50 lectures des prévisions au même instant, depuis le poste par un tunnel. Les deux listes sont mesurées en alternance, de 18 h 45 à 18 h 49 UTC. 95e centile, cible de 1 000 ms :

| Liste | Poids compressé | Adresse jamais lue | Adresse lue quelques secondes plus tôt |
| --- | ---: | --- | --- |
| Complète, l'ancienne | 45 Ko | 1 780, 1 371, 791, 1 372, 948 et 1 128 ms | 1 122, 948, 905, 892, 1 066 et 1 047 ms |
| Allégée, celle du site | 17 Ko | 601, 616, 1 262, 692, 755 et 694 ms | 810, 729, 566, 556, 754 et 589 ms |

- **Cible tenue dans 11 séries sur 12** avec la liste allégée, contre 5 sur 12 avec l'ancienne. La série à 1 262 ms n'est pas expliquée.
- Aucune lecture en erreur dans ces 24 séries. Huit autres séries, prises trop vite, ont été écartées : la limite de 600 lectures par minute a refusé une partie des demandes, comme prévu.

## Complément : une limite de lectures par visiteur

**Mise en service, 30 décembre 2026 à 15 h 00 UTC : PASS.** Version `077ac91`, CI réussie, sauvegarde juste avant.

| Contrôle | Résultat |
| --- | --- |
| Coupure des lectures | Environ 1 min 10 s, aucune collecte manquée |
| Contrôle de la pile | **PASS** : santé, prévisions, modèle en ombre, copie hors de la VM, sauvegarde relue |
| Registre | Intact : mêmes empreintes avant et après pour 26 352 prévisions et 48 954 évaluations |
| Parcours sur le site en service | **PASS** : 15 contrôles, aucune erreur de page |
| Un visiteur trop gourmand | 700 lectures en 8 secondes avec 250 adresses inventées : arrêté après 502, le parcours juste avant ayant déjà utilisé une partie de sa minute |
| Un autre visiteur au même moment | Servi normalement |
| Journaux | Aucune adresse annoncée n'y figure |

## Complément : préparation de l'ouverture au public

**Mise en service, 30 décembre 2026 à 15 h 23 UTC : PASS.** Version `33edcf6`, CI réussie, sauvegarde juste avant. Le site reste privé.

| Contrôle | Résultat |
| --- | --- |
| Profil public, en CI | **PASS** sur x86 et ARM64 : HTTPS avec un certificat local, en-têtes, administration et documentation de l'API refusées |
| Coupure des lectures | Environ 1 min 40 s, aucune collecte manquée |
| Contrôle de la pile | **PASS** à 15 h 27 UTC. Un premier passage s'était arrêté : à 15 h 11, la source avait signalé des chiffres en retard |
| Registre | Intact : mêmes empreintes avant et après pour 26 352 prévisions et 49 062 évaluations |
| Parcours sur le site en service | **PASS** : 15 contrôles, dont la page « À propos », aucune erreur de page |

Reste à faire à l'ouverture : obtenir le vrai certificat et lancer `scripts/cloud/check_public.sh` depuis une autre machine.

## Complément : sécurité avant l'ouverture au public

Relecture du 30 décembre 2026, de 15 h 57 à 16 h 30 UTC. Le site était encore privé. Les durées viennent de la VM, sauf mention contraire.

| Point vérifié | Avant | Après |
| --- | --- | --- |
| Adresse piégée (`hours=61#&hours=61&hours=3`) | Les autres visiteurs reçoivent la réponse du piège, à travers Caddy aussi | Sans effet (poste) |
| 200 listes demandées puis abandonnées, un autre visiteur lit | 503, puis 9 s d'attente (poste, base simulée) | Toujours servi : 0,18 s en général, 2,3 s au pire (poste, base simulée) |
| Bilan complet des prévisions | 3,0 s, registre entier en mémoire | 1,8 s, moyennes faites par la base |
| Écart entre les deux calculs du bilan, vraies données | | 0,00000000000001 au plus |
| Script de 555 Ko demandé en boucle | Compressé à chaque fois | 4 ms de processeur par demande |
| Connexion qui envoie une ligne par seconde | | Coupée après 11 s |
| Journaux des conteneurs | Sans limite de taille | 30 Mo par service |
| SSH avec le compte `root` ou `opc` | Accepté avec une clé connue | Refusé |

Tests du poste : 308 tests Python réussis et 1 ignoré, 24 tests du site réussis. `scripts/cloud/check_public.sh` a été lancé contre l'ancienne API et signale bien la faille.

Alertes connues sans correctif publié : `orjson` 3.13.0, chargé par une dépendance de l'assistant mais jamais appelé sur une donnée de visiteur, et `lightgbm` 4.7.0, qui ne lit que des modèles entraînés ici et vérifiés par leur empreinte.

Limite acceptée : une attaque venue de très nombreuses adresses pourrait encore ralentir ou couper le site.

## Complément : ouverture au public

**Ouverture, 30 décembre 2026 à 17 h 10 UTC : PASS.** Version `3d4d412`, CI réussie sur x86 et ARM64, sauvegarde juste avant.

| Contrôle | Résultat |
| --- | --- |
| Bascule en privé, puis en public | Coupures d'environ 1 min 50 s, puis 26 s. Aucune collecte manquée |
| Contrôle de la pile | **PASS** |
| Registre | Mêmes empreintes avant et après la bascule : 26 568 prévisions et 49 494 évaluations |
| Certificat | Let's Encrypt, obtenu au premier essai. TLS 1.2 et 1.3 seulement |
| `check_public.sh` depuis une autre machine | **PASS** : administration, base, API directe et accès de l'opérateur fermés, adresses piégées sans effet |
| Attaques simultanées pendant 40 s (bilans, exports, questions, envois de 5 Mo, 40 connexions qui traînent) | Un visiteur normal est toujours servi : 57 lectures, aucun refus, 0,1 s en général, 1,8 s au pire |
| 900 lectures en 7 s avec des adresses inventées, depuis l'extérieur | 390 refusées, un autre visiteur servi normalement |
| Pages publiques sur ordinateur et téléphone | Aucune demande en échec, aucun cookie, aucun appel à un autre site |
| Parcours complet, par l'accès de l'opérateur | **PASS** |
| Redémarrage complet de la machine | Site revenu seul en moins de 3 min, pare-feu et collecte aussi |

Charge, 50 lecteurs au même instant à travers le tunnel, objectif d'une seconde pour 95 % des réponses : 5 séries sur 8 sous l'objectif juste après le redémarrage (1,19 s au pire), puis 11 sur 12 deux minutes plus tard (2,15 s au pire). Aucune lecture refusée. Depuis son redémarrage, l'hébergeur avait retenu 35 % du temps de processeur de la machine.

Les attaques simultanées ont été menées depuis la VM, avant l'ouverture. Aucun essai n'a été fait avec un grand nombre d'adresses.

## Complément : site plus léger

Essais du 31 décembre 2026, sur le poste, avec les données du site en ligne ([ADR 0016](../../docs/decisions/0016-un-site-plus-leger.md)). L'assistant et la page technique étaient servis par la base du poste, arrêtée au 29 décembre.

| Contrôle | Résultat |
| --- | --- |
| Tests Python | **PASS** : 309 réussis, 1 ignoré |
| Tests du site et types | **PASS** : 24 sur 24, aucune erreur de type |
| Parcours dans le navigateur, trois passages de suite | **PASS** : 18 contrôles, aucune erreur de page, aucun appel à un autre site |
| Onze écrans, de 320 à 1500 px | Aucun défilement horizontal |
| Contraste de chaque texte, 13 écrans, thèmes clair et sombre | Aucun sous le niveau AA |
| Boutons et liens isolés à 390 px | 44 px de haut au moins |
| Texte agrandi à 200 %, à 390, 640 et 1280 px | Rien ne déborde |
| Lectures refusées (429) et service absent (503), simulés | Message simple, « n. d. » à la place des chiffres, question gardée |
| Retour en arrière après un défilement | Même hauteur de lecture |
| 18 questions courantes à l'assistant | Relues une à une, aucune réponse fausse |

Pendant les essais, deux chargements ont dépassé 30 secondes. Le serveur n'y est pour rien : il répond vite, et le pare-feu n'a rien rejeté. Quand un même poste ouvre des dizaines de connexions à la suite, environ une sur dix attend 3 secondes ou plus avant de s'établir. Cause probable, d'après une capture sur la VM : le routeur du poste réutilise trop vite les mêmes ports. Un visiteur ordinaire garde une seule connexion.

Non essayé : un vrai lecteur d'écran, un vrai téléphone et d'autres navigateurs que Chrome.

### Mise en ligne

Version `ceeab93` en service depuis le 31 décembre 2026, 22 h 00 UTC.

| Contrôle sur le site en ligne | Résultat |
| --- | --- |
| Tests GitHub, sur x86 et ARM64 | **PASS** au troisième essai. Aux deux premiers, l'étape HTTPS a échoué sur la machine ARM64 : port 443 déjà pris. Même code à chaque essai, cause exacte non établie |
| Sauvegarde juste avant la bascule | Faite à 21 h 55 UTC |
| Coupure pendant la bascule | Un peu moins de trois minutes |
| Prévisions et évaluations déjà enregistrées | Identiques avant et après |
| `check_public.sh` et `check_stack.sh` | **PASS** |
| Parcours complet, par l'accès de l'opérateur | **PASS** : 18 contrôles, aucune erreur de page |
| Pages publiques sur ordinateur et téléphone | Aucune demande en échec, aucun cookie |
| 18 questions courantes à l'assistant, avec les chiffres du jour | Relues une à une, aucune réponse fausse |
| Services après la bascule | Aucun redémarrage, aucune erreur 5xx |
| Première collecte avec la nouvelle version | Réussie à 22 h 11 UTC, relevé de 21 h 50 UTC affiché |
