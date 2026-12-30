# Architecture

Comment Fluxivance est construit aujourd'hui. Les besoins de départ sont dans le [cahier des charges](CAHIER_DES_CHARGES.md#architecture-et-technologies).

1. [Vue d'ensemble](#1-vue-densemble)
2. [Le trajet d'un relevé](#2-le-trajet-dun-relevé)
3. [Services](#3-services)
4. [Base de données](#4-base-de-données)
5. [API](#5-api)
6. [Sécurité](#6-sécurité)
7. [Pannes prévues](#7-pannes-prévues)
8. [Écarts avec le cahier](#8-écarts-avec-le-cahier)

## 1. Vue d'ensemble

<img src="architecture.svg" alt="Architecture : les relevés publics passent par le collecteur, avec une collecte de secours sur GitHub Actions, puis par quatre étapes, brut, relevés, prévisions et preuves. L'API lit la base sans pouvoir écrire et sert le site et l'assistant" width="100%">

La lumière suit le trajet d'un relevé, de la source au site. Les logos viennent de [Simple Icons](https://simpleicons.org) (CC0) et restent les marques de leurs propriétaires.

Trois principes expliquent presque tous les choix :

- **La collecte, la prévision et la lecture sont séparées.** Une panne de l'une n'arrête pas les autres.
- **La base refuse les erreurs.** Les règles de temps et l'interdiction de modifier le registre sont des contraintes PostgreSQL, pas seulement du code Python.
- **Tout se refait.** Le brut est gardé, chaque prévision cite ses entrées et ses empreintes. Le 23 décembre 2026, 7 128 prévisions ont été refaites à l'identique depuis les fichiers bruts.

## 2. Le trajet d'un relevé

1. Le collecteur lit le flux toutes les 15 minutes, vérifie sa forme, son attribution et les trois hôpitaux.
2. Il écrit la réponse reçue, compressée, sous son empreinte SHA-256, puis les mesures dans `ed_observation`. Une valeur corrigée par le ministère devient une révision, l'ancienne reste.
3. Toutes les 5 minutes, le service de prévision regarde s'il existe un relevé plus récent. Si oui, il fige les entrées connues à cet instant (`feature_snapshot`) et inscrit une prévision par hôpital, mesure, horizon et modèle.
4. À l'échéance, il cherche le relevé publié à 10 minutes près et inscrit une évaluation. Sans relevé après 24 heures, l'échéance est marquée manquante.
5. L'API lit la base avec un compte qui ne peut pas écrire. Le site et l'assistant passent tous deux par elle.

Une seule règle de temps gouverne le tout : `known_at <= cutoff_at <= generated_at < target_at`.

## 3. Services

| Service | Rôle | Code |
| --- | --- | --- |
| `db` | PostgreSQL 16, joignable seulement depuis le réseau privé des conteneurs | `migrations` |
| `init` | Applique les migrations et crée les comptes, puis s'arrête | `infra/entrypoint.py` |
| `scheduler` | Collecte toutes les 15 minutes | `services/collectors` |
| `forecaster` | Prévisions, vérification et modèle en ombre, 320 Mo de mémoire au plus | `services/forecasting`, `services/validation`, `ml` |
| `api` | Lecture, exports, fiches de preuve, assistant | `apps/api`, `services/agent`, `services/context` |
| `web` | Caddy : sert le site compilé et relaie l'API sur la même adresse | `apps/web`, `infra/Caddyfile` |

`scheduler` et `forecaster` sont des profils Compose : on peut lancer le site sans eux. Le détail est dans [`infra/README.md`](../infra/README.md).

Leur état se lit sur le site, à la page « Fonctionnement technique » :

![Page Fonctionnement technique : la dernière collecte, les passages en échec, les modèles et le registre, lus dans la base](captures/moteur.png)

Sur un poste Windows, les mêmes programmes tournent sans conteneur grâce à [`scripts/observatoire.ps1`](../scripts/observatoire.ps1) et [`scripts/local_archive.ps1`](../scripts/local_archive.ps1).

## 4. Base de données

| Table | Contenu |
| --- | --- |
| `territory`, `site`, `source` | Territoire, hôpitaux et source, avec son attribution |
| `source_contract` | Version des droits et du format sous laquelle chaque fichier a été reçu |
| `raw_snapshot` | Chaque réponse reçue : heure, code HTTP, empreinte, emplacement |
| `ed_observation` | Les mesures par hôpital et par heure, avec leurs révisions |
| `job_run`, `online_run` | Journal des collectes, sur la machine et en ligne |
| `model_registry` | Les modèles, leur configuration et leur version |
| `feature_snapshot` | Les entrées figées d'une prévision |
| `forecast` | Les prévisions et les abstentions |
| `observation_target` | Quel relevé sert de référence à quelle heure visée |
| `evaluation` | Le résultat de chaque vérification, avec ses révisions |

Les cinq tables du registre (`model_registry`, `feature_snapshot`, `forecast`, `observation_target`, `evaluation`) sont en ajout seulement : un déclencheur refuse toute modification, suppression ou remise à zéro. Un autre recalcule l'erreur avant d'accepter une évaluation. Voir [`0004_prevision.py`](../migrations/versions/0004_prevision.py).

Les heures sont en UTC dans la base et en heure de l'Est à l'écran. Une valeur absente reste nulle. Une occupation au-delà de 100 % est gardée.

## 5. API

Lecture seule, sous `/api/v1`. La documentation interactive est sur `/api/docs`, sauf sur le site public.

| Adresse | Ce qu'elle donne |
| --- | --- |
| `territories`, `sites` | Le territoire et ses hôpitaux |
| `sites/{id}/latest`, `sites/{id}/history` | Le dernier relevé et l'historique |
| `sites/{id}/forecasts`, `forecasts/{id}/proof` | Les prévisions et la fiche de preuve. `brief=true` donne la liste sans les empreintes, celle que le site affiche |
| `validation/metrics` | Les scores par modèle, mesure et horizon |
| `archive/coverage`, `sources`, `context` | La couverture, les sources et le calendrier |
| `health`, `health/collections`, `engine` | L'état de la chaîne |
| `reports/export` | L'export CSV |
| `assistant/query` | Une question à l'assistant (POST, réponse en continu) |
| `admin/...` | Les journaux, protégés par un jeton |

Guide complet : [`apps/api/README.md`](../apps/api/README.md).

## 6. Sécurité

- L'API utilise un compte PostgreSQL qui ne peut que lire. L'écriture est réservée au collecteur et au service de prévision.
- Les secrets sont des fichiers hors du dépôt, distribués conteneur par conteneur.
- Le site ne charge rien d'un tiers : polices, scripts et styles viennent de la même adresse, ce que vérifie le parcours navigateur.
- Les conteneurs de l'application ont un disque en lecture seule, aucun privilège système et une mémoire bornée. La base et l'API n'ont pas d'accès à Internet, et seul le serveur web a des ports publiés.
- L'assistant n'écrit rien, ne compose aucune requête SQL et ne navigue pas sur le web.
- Chaque visiteur a sa propre limite, et une lecture compte selon le travail qu'elle demande. Les gros calculs passent un par un : un seul visiteur ne peut pas bloquer le site pour les autres.
- Le site public n'accepte que des lectures et de courtes questions à l'assistant. L'administration et la documentation de l'API n'y sont pas publiées.
- La VM n'accepte SSH que par clé, pour un seul compte, et limite les connexions de chaque adresse ([réglages](../infra/DEPLOIEMENT_GRATUIT.md#ce-que-fait-harden_vmsh)).
- Les actions de la CI, les images Docker et les paquets Python sont épinglés à une version exacte, vérifiée par son empreinte.

## 7. Pannes prévues

| Panne | Ce qui se passe |
| --- | --- |
| La source ne répond pas | Un nouvel essai, puis le passage suivant. L'écran affiche « Chiffres anciens » après deux heures |
| La source refuse l'accès (401, 403, 410, 451) | La collecte se suspend jusqu'à ce que quelqu'un regarde |
| Le format change | Le fichier va en quarantaine, aucune mesure n'est inscrite |
| Des valeurs manquent | Elles restent absentes, le modèle s'abstient au besoin |
| Le modèle en ombre est absent ou altéré | Il est ignoré, les modèles simples et la vérification continuent |
| La base est injoignable | L'API répond 503 et le site garde les dernières valeurs, datées |
| La VM est perdue | Reprise sur une VM neuve en 30 min 32 s, chronométrée le 23 décembre 2026 |

## 8. Écarts avec le cahier

| Cahier | Ce qui est en place | Pourquoi |
| --- | --- | --- |
| Suivi des modèles par MLflow | Un manifeste par paquet et la table `model_registry` : empreintes, versions, données et commit | Un service de moins à tenir. Proposé, à confirmer ([ADR 0014](decisions/0014-suivi-des-modeles-sans-mlflow.md)) |
| Table `weather_observation` | Absente | La météo a été étudiée puis écartée ([ADR 0010](decisions/0010-meteo-et-alerte.md)) |
| Accueil en trois cartes | Trois pistes alignées | Trois cartes côte à côte se lisent comme un classement ([ADR 0004](decisions/0004-interface-pli-cachete.md)) |
| Hébergement sur un VPS payant | VM Oracle gratuite | [ADR 0003](decisions/0003-hebergement-prototype.md) et [ADR 0007](decisions/0007-exploitation-sans-poste.md) |
