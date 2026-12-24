# Fluxivance

**Un observatoire indépendant des urgences du Saguenay : il archive les relevés publics, prévoit les prochaines heures et montre ses erreurs.**

Fluxivance suit trois urgences : Jonquière, Chicoutimi et La Baie. Il garde chaque relevé publié par le ministère de la Santé et des Services sociaux (MSSS), sans classer les hôpitaux. Ses prévisions à 1, 3 et 6 heures sont scellées avant l'échéance, puis comparées au relevé réel.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/captures/observer-sombre.png">
  <img src="docs/captures/observer.png" alt="Accueil : les trois urgences, le nombre de personnes en attente, la courbe des 24 dernières heures et les prévisions">
</picture>

> Fluxivance ne fait ni triage, ni diagnostic, ni recommandation de lieu de soins. Il n'utilise aucune donnée individuelle. Urgence : 911. Info-Santé : 811.

## Sommaire

1. [Ce que fait le projet](#1-ce-que-fait-le-projet)
2. [Le site en images](#2-le-site-en-images)
3. [Architecture](#3-architecture)
4. [Principes](#4-principes)
5. [Démarrer en local](#5-démarrer-en-local)
6. [Tests](#6-tests)
7. [Où en est le projet](#7-où-en-est-le-projet)
8. [Limites connues](#8-limites-connues)
9. [Ce qui reste à faire](#9-ce-qui-reste-à-faire)
10. [Documentation](#10-documentation)
11. [Données et licence](#11-données-et-licence)

## 1. Ce que fait le projet

1. **Collecter.** Toutes les 15 minutes, un collecteur lit le flux public de [Temps aux Urgences](https://patient.quebec/donnees). Il garde la réponse telle que reçue, son empreinte SHA-256 et chaque correction du fournisseur.
2. **Vérifier la source.** Une source ne sert qu'après une décision écrite sur ses droits, son format et sa couverture ([rapport](reports/data_audit/qualification.md)).
3. **Prévoir.** Un modèle ne reçoit que ce qui était connu au moment du calcul. Trois modèles simples servent de références, et tout autre modèle doit faire mieux qu'eux sur les mêmes cas.
4. **Sceller, puis comparer.** Une prévision enregistrée ne peut plus être modifiée. À l'échéance, elle est comparée au relevé publié, et chacun peut refaire le calcul de l'erreur.
5. **Répondre.** Un assistant répond en français à partir de l'archive, cite ses pièces et s'abstient quand il n'a pas de preuve.

## 2. Le site en images

Captures du 23 décembre 2026, avec les données réelles du jour.

| Un hôpital | Une prévision passée et sa preuve |
| --- | --- |
| ![Page d'un hôpital : personnes en attente, personnes présentes, civières occupées et courbe des 24 heures](docs/captures/etablissement.png) | ![Une prévision passée : ce qui était prévu, le chiffre publié ensuite et l'écart](docs/captures/preuve.png) |
| **Une question et sa réponse** | **La fiabilité des prévisions** |
| ![Page des questions : la question, la réponse et les chiffres utilisés](docs/captures/interroger.png) | ![Page Fiabilité : l'écart moyen de chaque hôpital à 1, 3 et 6 heures](docs/captures/verifier.png) |

| Vue | Ce qu'on y trouve |
| --- | --- |
| **Accueil** | Combien de personnes attendent dans chaque hôpital, d'ouest en est, si c'est plus que d'habitude, et ce qui est prévu. Les trous de la courbe sont hachurés, jamais comblés |
| **Un hôpital** | Les trois chiffres du moment, leur évolution, les heures chargées, l'origine de chaque relevé et un export CSV |
| **Prévisions** | Le nombre prévu dans 1, 3 et 6 heures, avec l'écart moyen mesuré jusqu'ici |
| **Fiabilité** | De combien le site se trompe, les prévisions passées avec leur preuve, et les sources |
| **Habitudes** | Les heures où il y a le plus de monde, puis le calendrier et les jours fériés |
| **Poser une question** | Des réponses en français, avec les chiffres utilisés |
| **Fonctionnement technique** | L'état de la collecte, de l'archive, des modèles et du registre |
| **Administration** | Les journaux de collecte, protégés par un jeton |

Chaque page commence par la réponse, en mots courants. Les détails techniques sont repliés ou regroupés sur une page à part ([décision 0013](docs/decisions/0013-un-site-pour-tout-le-monde.md)). Le site est en français, en thème clair ou sombre, utilisable au clavier (`Ctrl+K` ouvre la recherche) et sur téléphone. Aucune couleur ne juge une valeur.

<img src="docs/captures/mobile.png" alt="L'accueil sur téléphone" width="280">

## 3. Architecture

```mermaid
flowchart TB
    S["Flux public<br/>patient.quebec"] --> C["Collecteur<br/>services/collectors"]
    C --> R[("Fichiers bruts<br/>gzip et SHA-256")]
    C --> DB[("PostgreSQL 16<br/>relevés et révisions")]
    DB --> F["Données connues au moment du calcul<br/>packages/features"]
    F --> B["Modèles simples<br/>ml/baselines"]
    F --> M["LightGBM, à l'essai<br/>ml/classical"]
    B --> L[("Registre des prévisions<br/>ajout seulement")]
    M --> L
    L --> V["Comparaison au relevé<br/>services/validation"]
    DB --> API["API de lecture<br/>apps/api"]
    L --> API
    V --> API
    API --> W["Site<br/>apps/web"]
    API --> A["Assistant<br/>services/agent"]
    A --> W
```

| Dossier | Contenu |
| --- | --- |
| `apps/api` | API FastAPI en lecture seule |
| `apps/web` | Site React, TypeScript et Vite, graphiques ECharts |
| `services` | Collecteurs, calendrier, émission des prévisions, comparaison, assistant |
| `packages/features` | Construction des entrées connues au moment du calcul |
| `ml` | Modèles simples, LightGBM, Chronos-2, TimesFM 2.5 et mesures |
| `migrations` | Schéma PostgreSQL (Alembic) |
| `infra` | Docker Compose, Caddy, installation sur une machine gratuite |
| `scripts` | Audit des sources, contrôle de l'archive, outils d'exploitation |
| `tests` | Tests Python et parcours dans le navigateur |
| `docs`, `reports` | Documentation, décisions, preuves et résultats mesurés |

| Couche | Outils | Versions |
| --- | --- | --- |
| Serveur | Python, FastAPI, Pydantic, psycopg | 3.12, 0.165.1, 2.14.4, 3.3.9 |
| Base | PostgreSQL | 16 |
| Modèles | LightGBM, Chronos-2, TimesFM 2.5 | 4.7.0, puis [révisions épinglées](ml/deep/checkpoints.json) |
| Assistant | LangGraph, Qwen3-4B-Instruct-2507 en local (facultatif) | 1.2.25 |
| Site | React, TypeScript, Vite, ECharts | 19.3.1, 7.0.2, 8.4.1, 6.1.0 |
| Exploitation | Docker Compose, Caddy, GitHub Actions | [`infra`](infra/README.md) |

Le détail est dans le [document d'architecture](docs/ARCHITECTURE.md).

## 4. Principes

- **Pas de fuite du futur.** Pour toute prévision : `known_at <= cutoff_at <= generated_at < target_at`. Les instants sont stockés en temps universel (UTC).
- **Rien ne se réécrit.** Prévisions, corrections et comparaisons s'ajoutent sans jamais remplacer. La base elle-même refuse la modification.
- **Absent n'est pas zéro.** Une valeur manquante s'affiche « n. d. ». Une occupation de plus de 100 % est gardée telle quelle.
- **Aucun chiffre inventé.** Les données de démonstration vivent dans une base à part, sont marquées « synthétique » et n'entrent dans aucun résultat.
- **Les mauvais résultats sont publiés.** Un modèle qui ne bat pas la référence reste « en ombre » : mesuré aux mêmes heures, mais pas affiché.

## 5. Démarrer en local

Il faut Python 3.12 et Node 22.12 ou plus récent. Les commandes sont pour PowerShell. La base locale utilise les programmes de PostgreSQL 16, à placer dans `data/tooling/pgsql` (l'archive Windows de PostgreSQL, sans installation, suffit).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.txt -r services/collectors/requirements.txt -r tests/requirements.txt
cd apps/web; npm ci; npm run build; cd ../..
```

La connexion à la base se règle par les variables décrites dans [`.env.example`](.env.example). Ensuite :

| Commande | Ce qu'elle fait |
| --- | --- |
| `.\scripts\local_archive.ps1 setup` | Prépare la base locale : comptes, mots de passe et tables. À faire en premier |
| `.\.venv\Scripts\python.exe -m alembic upgrade head` | Met les tables à la dernière version |
| `.\scripts\observatoire.ps1 start` | Lance le site et l'API sur `http://127.0.0.1:8765` |
| `.\scripts\observatoire.ps1 status` | Dit si le site répond |
| `.\scripts\local_archive.ps1 status` | Donne l'état de la collecte sur le poste |

La documentation de l'API est servie sur `/api/docs`. Pour une installation avec Docker, suivre [`infra/README.md`](infra/README.md).

## 6. Tests

Les tests demandent deux listes de plus :

```powershell
.\.venv\Scripts\python.exe -m pip install -r ml/classical/requirements.txt -r tests/browser/requirements.txt
```

| Commande | Ce qu'elle fait |
| --- | --- |
| `.\.venv\Scripts\python.exe -m pytest tests scripts/cloud -q -rs` | Tests Python. Ceux de la base ne tournent que si `PGDATABASE` vaut `fluxivance_synthetic`, une base de données fabriquées. Sinon ils sont sautés, et la commande le dit |
| `cd apps/web; npm test` | Tests du site |
| `.\.venv\Scripts\python.exe tests/browser/observatoire.py --url http://127.0.0.1:8765 --out reports/observatoire` | Parcours complet dans un vrai navigateur, chiffres comparés à l'API |
| `.\.venv\Scripts\python.exe tests/browser/captures.py --url http://127.0.0.1:8765 --out docs/captures` | Reprend les captures de cette page |

L'intégration continue ([`ci.yml`](.github/workflows/ci.yml)) rejoue les tests Python et ceux du site à chaque poussée sur `main` et à chaque demande de fusion. Elle construit et démarre aussi les images Docker. Les résultats détaillés sont dans la [recette](reports/observatoire/recette.md).

## 7. Où en est le projet

État au 23 décembre 2026. La plateforme tourne depuis le 11 décembre sur une petite machine virtuelle (VM) gratuite, et les prévisions réelles depuis le 20 décembre. Le site n'est pas encore ouvert au public.

| Jalon | État |
| --- | --- |
| G1, sept jours de collecte | Accepté le 20 décembre |
| G2, historique et contexte | Fait, sauf l'import des archives historiques dans la base |
| G3, registre des prévisions | En service depuis le 20 décembre |
| G4, écrans, preuves, reprise après panne | Vérifié point par point, reste à accepter. Reprise complète en 30 min 32 s |
| G5, assistant | Essayé : 90 % de réponses justes pour un objectif de 95 % |
| G6, comparaison des modèles | Faite sur archives, à confirmer sur les prévisions réelles |
| G7, livraison technique | En cours |

Ce que disent les mesures jusqu'ici :

- Sur les archives historiques, LightGBM fait mieux que le meilleur modèle simple dans 37 cas sur 45 (3 hôpitaux, 3 mesures, 5 échéances de 1 à 24 heures), TimesFM 2.5 dans 34 et Chronos-2 dans 31 ([modèles neuronaux](reports/backtest/retrospectif_20261212/README.md), [LightGBM](reports/backtest/apprentissage_classique_20261212/README.md)).
- Rejoué sur la semaine du 13 au 20 décembre, LightGBM ne bat le dernier relevé connu qu'à 6 heures ([rapport](reports/backtest/rejeu_20261220/README.md)). Les premiers jours de prévisions réelles lui sont plus favorables pour les personnes en attente, mais c'est trop court pour conclure : il reste en ombre jusqu'aux bilans.
- Apprendre aussi des autres urgences du Québec ne réduit l'erreur que de 1 % : trop peu pour changer de modèle ([étude](reports/backtest/toutes_urgences_20261223/README.md)).
- La météo et l'alerte de dépassement ont été étudiées puis écartées pour l'instant ([décision](docs/decisions/0010-meteo-et-alerte.md)).

## 8. Limites connues

- **Peu de recul.** Quelques jours de prévisions réelles ne prouvent rien. La règle des bilans est [fixée d'avance](docs/decisions/0011-regle-des-bilans.md).
- **Trous de la source.** Le fournisseur ne publie pas toujours les nombres de patients : 122 heures sur 168 pendant la semaine de référence.
- **Charge.** L'objectif d'une seconde avec 50 lecteurs simultanés n'est pas atteint sur la petite machine : jusqu'à 2,1 secondes pour une adresse neuve, et une série à 6,2 secondes inexpliquée.
- **Assistant en ligne.** Il répond par règles, sans modèle de langage, et s'abstient donc souvent. Le modèle Qwen ne tourne que sur un poste.
- **Petit territoire.** Trois hôpitaux d'une même région : rien ne permet d'étendre les résultats ailleurs.

## 9. Ce qui reste à faire

1. Prononcer l'acceptation de G4 et trancher G5.
2. Réapprendre LightGBM chaque semaine.
3. Essayer d'adapter Chronos-2 aux données locales (méthode LoRA, un réglage fin et léger) et publier le résultat, bon ou mauvais.
4. Publier les bilans à 30, 60 et 90 jours : 20 janvier, 19 février et 21 mars 2027.
5. Refaire l'étude de la météo après l'hiver.

Le détail est dans la [feuille de route](docs/DEVELOPMENT_ROADMAP.md) et le [suivi des exigences](docs/BACKLOG.md).

## 10. Documentation

| Document | Pour quoi faire |
| --- | --- |
| [Index de la documentation](docs/README.md) | Trouver le bon document |
| [Cahier des charges](docs/CAHIER_DES_CHARGES.md) | Savoir ce qui est exigé |
| [Architecture](docs/ARCHITECTURE.md) et [décisions](docs/decisions) | Comprendre les choix |
| [Guide d'exploitation](docs/EXPLOITATION.md) | Faire tourner la plateforme et réparer une panne |
| [Collecte en ligne](infra/COLLECTE_EN_LIGNE.md) | Comprendre la copie publique de l'archive |
| [Installation sur une machine gratuite](infra/DEPLOIEMENT_GRATUIT.md) | Refaire l'hébergement |
| [Contribuer](CONTRIBUTING.md) et [journal des modifications](CHANGELOG.md) | Proposer un changement, suivre l'historique |

## 11. Données et licence

Les relevés viennent du ministère de la Santé et des Services sociaux du Québec, diffusés par [Temps aux Urgences](https://patient.quebec/donnees) sous licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr). L'attribution exacte de chaque source est dans le [registre](config/sources.yaml). Fluxivance est un projet indépendant, sans lien avec le ministère, les hôpitaux ou Temps aux Urgences.

Aucune licence n'est encore accordée sur le code : tous droits réservés.
