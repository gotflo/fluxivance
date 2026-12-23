# Fluxivance

**Predictive Healthcare Intelligence.** L'intelligence qui anticipe les flux hospitaliers.

Observer, Comprendre, Anticiper, Vérifier.

Fluxivance est un observatoire indépendant des urgences hospitalières. Il archive les relevés publics agrégés du ministère de la Santé et des Services sociaux (MSSS) pour trois urgences du Saguenay : Jonquière, Chicoutimi et La Baie. Il les présente sans classement et prépare des prévisions horaires. Chaque prévision est scellée avant son échéance, puis confrontée au relevé publié.

Le projet ne fait ni triage, ni diagnostic, ni recommandation de lieu de soins. Il n'utilise aucune donnée individuelle. Urgence : 911. Info-Santé : 811.

## Sommaire

- [Ce que fait la plateforme](#ce-que-fait-la-plateforme)
- [Fonctionnalités](#fonctionnalités)
- [Architecture](#architecture)
- [Règles qui ne se négocient pas](#règles-qui-ne-se-négocient-pas)
- [Pile technique](#pile-technique)
- [État du projet et jalons](#état-du-projet-et-jalons)
- [Démarrer en local](#démarrer-en-local)
- [Collecte](#collecte)
- [Tests et recette](#tests-et-recette)
- [Documentation](#documentation)
- [Données, licence et attribution](#données-licence-et-attribution)

## Ce que fait la plateforme

1. **Collecter.** Toutes les 15 minutes, un collecteur lit le flux public de [Temps aux Urgences](https://patient.quebec/donnees). Il conserve la réponse brute compressée, son empreinte SHA-256 et chaque révision.
2. **Qualifier.** Une source n'est utilisée qu'après une décision documentée sur ses droits, son format et sa couverture. Le registre est dans [`config/sources.yaml`](config/sources.yaml) et le rapport dans [`reports/data_audit/qualification.md`](reports/data_audit/qualification.md). Une réponse HTTP 200 ne vaut ni licence ni validation.
3. **Prévoir.** Les modèles reçoivent uniquement ce qui était connu à l'instant de coupure. Trois baselines servent de références. LightGBM, Chronos-2 et TimesFM 2.5 sont évalués contre elles, sur les mêmes sites, cibles et origines. LightGBM tourne en ombre : il est mesuré sur des échéances réelles, sans que ses prévisions soient affichées.
4. **Sceller et vérifier.** Chaque prévision est inscrite dans un registre en ajout seulement, avec ses entrées, ses instants et ses empreintes. À l'échéance, elle est rapprochée du relevé publié. L'erreur se recalcule à partir de la fiche de preuve.
5. **Répondre.** Un agent local répond en langage naturel. Il n'appelle que des outils en lecture seule et cite chaque pièce consultée. Sans preuve, il s'abstient.

## Fonctionnalités

| Vue | Ce qu'on y trouve |
| --- | --- |
| **Observer** | Une piste par établissement, toujours dans l'ordre d'ouest en est. Chaque piste montre la trace observée sur 24 heures ou 7 jours, la zone scellée des prévisions et le dernier relevé : attente, présents, occupation des civières, heure et fraîcheur. Les trous sont hachurés et nommés, jamais interpolés. |
| **Établissement** | L'historique par indicateur, en vue tableau ou graphique, avec les profils horaires et la matrice de couverture heure par jour. On y trouve la provenance de chaque relevé (lot, révision, empreinte) et un export CSV sourcé. |
| **Comprendre** | Le calendrier America/Toronto : jours fériés, saisons, changements d'heure. On y voit aussi le contexte en cours de qualification. |
| **Anticiper** | Les prévisions scellées par site, cible et horizon (1, 3 et 6 heures), avec la médiane, l'intervalle q10 à q90 et le statut du modèle. Tant que le registre est vide, l'écran explique pourquoi. |
| **Vérifier** | La validation prospective, le registre des preuves et les sources de données classées par cycle de qualification. Chaque fiche de preuve comprend une chronologie, des empreintes, un sceau, un recalcul local de l'erreur et l'impression. |
| **Moteur** | L'état de la chaîne lu en direct : collecte, archive, modèles et poids installés, registre, agent et matériel audité. La page se relit toutes les 30 secondes. |
| **Interroger** | Des questions en langage naturel, avec la progression en direct (SSE), les appels d'outils visibles et les pièces citées. Un garde-fou refuse les demandes cliniques et toute écriture. |
| **Administration** | La consultation des journaux de collecte, protégée par un jeton. |

L'interface est en français canadien, en thème clair et sombre, et utilisable au clavier (`Ctrl+K` ou `/` ouvre la palette). Elle est adaptée au mobile, avec une barre d'onglets basse, et respecte `prefers-reduced-motion`. Aucune couleur ne juge une valeur : pas de vert, pas de rouge, pas de palmarès.

## Architecture

```mermaid
flowchart TB
    S["Flux public MSSS<br/>patient.quebec"] --> C["Collecteur<br/>services/collectors"]
    C --> R[("Archive brute<br/>gzip + SHA-256")]
    C --> DB[("PostgreSQL 16<br/>relevés et révisions")]
    DB --> F["Features au cutoff<br/>packages/features"]
    F --> B["Baselines<br/>ml/baselines"]
    F --> M["LightGBM en ombre<br/>ml/classical"]
    F --> D["Chronos-2, TimesFM 2.5<br/>ml/deep"]
    B --> L[("Registre des prévisions<br/>append-only")]
    M --> L
    D --> L
    L --> V["Rapprochement et scores<br/>services/validation"]
    DB --> API["API FastAPI<br/>apps/api"]
    L --> API
    V --> API
    API --> W["Observatoire<br/>React, apps/web"]
    API --> A["Agent<br/>LangGraph, Qwen3-4B"]
    A --> W
```

Les six modules de la plateforme :

| Module | Rôle | Dossiers |
| --- | --- | --- |
| **Fluxivance Data** | Collecte, archive brute, révisions, contrôle d'intégrité | `services/collectors`, `scripts/verify_archive.py`, `migrations` |
| **Fluxivance Context** | Calendrier, fériés, variables externes qualifiées | `services/context` |
| **Fluxivance Neural** | Features au cutoff, baselines, LightGBM, adaptateurs Chronos-2 et TimesFM, backtest rolling-origin | `packages/features`, `ml/` |
| **Fluxivance Verify** | Registre scellé, rapprochement, scores, fiches de preuve | `services/forecasting`, `services/validation`, `apps/api/ledger.py` |
| **Fluxivance Agent** | Graphe LangGraph : garde-fou, plan, outils en lecture seule, réponse, contrôle de fidélité | `services/agent` |
| **Fluxivance Insight** | API de lecture et observatoire web | `apps/api`, `apps/web` |

```text
apps/api            API FastAPI en lecture seule (relevés, registre, moteur, agent, administration)
apps/web            Observatoire React + TypeScript + Vite, graphiques ECharts
services/collectors Collecteur local planifié et collecteur en ligne (GitHub Actions)
services/context    Calendrier America/Toronto et contexte
services/forecasting Émission des prévisions, porte G1, modèles en ombre, démonstration synthétique
services/validation Rapprochement prévision et relevé, évaluations append-only
services/agent      Agent à outils : LangGraph, SSE, Qwen local, repli déterministe
packages/features   Construction des entrées connues au cutoff
ml/                 Baselines, LightGBM, adaptateurs deep learning, backtest, rejeu et scores
migrations/         Schéma PostgreSQL (Alembic)
infra/              Docker Compose, Caddy, déploiement gratuit, collecte en ligne
scripts/            Audit des sources, vérification et restauration de l'archive, outils locaux
tests/              Tests du produit (pytest), parcours navigateur (Playwright)
docs/               Cahier des charges V6.0, architecture, décisions (ADR), design
reports/            Preuves : audit des sources, recette, captures
```

## Règles qui ne se négocient pas

- **Temps.** Tous les instants sont stockés en UTC et le calendrier suit America/Toronto. Pour toute prévision : `known_at <= cutoff_at <= generated_at < target_at`.
- **Aucune fuite.** Aucune donnée future n'entre dans une prévision : pas de météo réalisée, pas de remplissage de la cible.
- **Registres en ajout seulement.** Les prévisions, les révisions d'observation et les évaluations sont append-only, ce que des déclencheurs PostgreSQL font respecter.
- **Null n'est pas zéro.** Une valeur absente s'affiche par un tiret et n'est jamais remplacée par 0. Une occupation supérieure à 100 % est conservée telle quelle.
- **Aucun chiffre inventé.** Les données de démonstration sont isolées dans une base `fluxivance_synthetic`. Elles sont marquées « synthétique » partout et exclues de tout tableau de performance réelle.
- **Pas de test verrouillé réutilisé.** Aucun réentraînement ni calibrage sur la période de test. Le champion est choisi sur des critères mesurés ; un modèle qui n'est pas champion reste en ombre : mesuré, jamais affiché.

## Pile technique

| Couche | Choix | Versions verrouillées |
| --- | --- | --- |
| Langage serveur | Python | 3.12 |
| Base | PostgreSQL, migrations Alembic | 16 |
| API | FastAPI, Pydantic, psycopg | 0.165.1, 2.14.4, 3.3.9 |
| Agent | LangGraph, Qwen3-4B-Instruct-2507 servi localement | LangGraph 1.2.25 |
| Apprentissage classique | LightGBM, régression quantile | 4.7.0 |
| Deep learning | Chronos-2 (amazon/chronos-2), TimesFM 2.5 (google/timesfm-2.5-200m-pytorch), PyTorch | révisions et empreintes dans [`ml/deep/checkpoints.json`](ml/deep/checkpoints.json) |
| Interface | React, TypeScript, Vite, ECharts, lucide-react | 19.3.1, 7.0.2, 8.4.1, 6.1.0, 1.87.0 |
| Typographie | Poppins (texte), Geist Mono (mesures et empreintes), servies localement | Fontsource 5.3.1 |
| Exploitation | Docker Compose, Caddy, GitHub Actions | voir [`infra/`](infra/README.md) |

Les dépendances Python sont verrouillées dans les `requirements.txt` de chaque service ; celles du web dans `apps/web/package-lock.json`. Le site ne charge aucune ressource externe : polices, scripts et styles sont servis par l'API sur la même origine.

## État du projet et jalons

Le projet avance par jalons de revue. Une prévision réelle ne sort qu'après G1.

| Jalon | Contenu | État au 23 décembre 2026 |
| --- | --- | --- |
| **G1 Données** | Sept jours de collecte continue par site, interruptions examinées | Accepté le 20 décembre ([ADR 0008](docs/decisions/0008-ouverture-g1.md)). Sur sept jours et par site : aucun passage manqué, un lot pour 165 heures sur 168, les nombres de patients pour 122. Les trous viennent du fournisseur et ne sont jamais comblés |
| **G2 Socle** | Trois sites, historique, contexte qualifié | Trois sites et historique local disponibles ; météo étudiée puis écartée, faute de gain ([ADR 0010](docs/decisions/0010-meteo-et-alerte.md)) |
| **G3 Registre prospectif** | Features au cutoff, baselines, registre append-only, rapprochement | En service sur la VM depuis le 20 décembre à 10 h 34 UTC : prévisions à 1, 3 et 6 heures pour les trois hôpitaux, scellées avant l'échéance puis vérifiées. LightGBM tourne en ombre. Les 7 128 premières ont été refaites à l'identique depuis les fichiers bruts |
| **G4 MVP expérimental** | Validation, fiches de preuve, exports, sauvegarde et reprise | Écrans et fiches de preuve réelles recettés le 23 décembre ; reprise complète sur une VM neuve en 30 min 32 s ([recette](reports/observatoire/recette.md)) ; reste l'acceptation |
| **G5 Démonstration** | Agent Qwen3-4B, LangGraph, SSE, sécurité | Essayé avec le vrai modèle sur un poste le 23 décembre ([recette](reports/agent/README.md)) : aucune donnée livrée aux 228 questions à refuser, dix questions servies à la fois, 90 % de réponses justes sur des questions neuves (objectif de 95 % manqué). En ligne, l'assistant répond par règles, sans le modèle |
| **G6 Rapport neuronal** | Chronos-2, TimesFM et apprentissage classique contre les baselines, champion ou repli | Comparatif rétrospectif du 12 décembre sur les archives historiques : TimesFM 2.5 bat le meilleur modèle simple dans 34 cas sur 45, Chronos-2 dans 31 ([rapport](reports/backtest/retrospectif_20261212/README.md)). LightGBM, sur les mêmes couples : 37 sur 45, sans aucun cas moins bien ([rapport](reports/backtest/apprentissage_classique_20261212/README.md)). Rejoué sur la semaine du 13 au 20 décembre, il ne dépasse le dernier relevé connu qu'à 6 heures ([rapport](reports/backtest/rejeu_20261220/README.md)) : il passe en ombre ([ADR 0009](docs/decisions/0009-modeles-en-ombre.md)), champion officiel inchangé |
| **G7 Livraison technique** | LoRA si le corpus le permet, ablations, robustesse, déploiement | En cours. [Ablations](reports/backtest/ablations_20261223/README.md) : seul le calendrier compte nettement ; météo et [alerte de dépassement](reports/backtest/alerte_20261223/README.md) écartées pour l'instant. Pannes provoquées sans perte. Reste l'adaptation LoRA |
| **G3 + 30, 60 et 90 jours** | Bilans prospectifs par site, cible et horizon | Outil prêt et règle fixée d'avance ([ADR 0011](docs/decisions/0011-regle-des-bilans.md)). Bilans définitifs les 20 janvier, 19 février et 21 mars 2027 |

Le détail par exigence se trouve dans le [backlog V6](docs/BACKLOG.md) et les décisions dans [`docs/decisions`](docs/decisions).

## Démarrer en local

Prérequis : Python 3.12, PostgreSQL 16 et Node 22.12 ou plus récent pour compiler le site. Node n'est pas requis à l'exécution.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.txt -r services/collectors/requirements.txt -r tests/requirements.txt
cd apps/web; npm ci; npm run build; cd ../..
```

Les paramètres PostgreSQL sont lus dans les variables `PGHOST`, `PGPORT`, `PGUSER`, `PGDATABASE` et `PGPASSFILE`. Aucun mot de passe n'est écrit dans le dépôt : voir [`.env.example`](.env.example). Pour créer le schéma :

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Pour lancer l'observatoire, l'API servant le site compilé sur `http://127.0.0.1:8765` :

```powershell
.\scripts\observatoire.ps1 start
.\scripts\observatoire.ps1 status
```

La documentation interactive de l'API est servie sur `/api/docs`. Pour un déploiement conteneurisé, voir [`infra/README.md`](infra/README.md).

## Collecte

**Sur le poste.** Le planificateur interroge la source toutes les 15 minutes. Il espace ses appels d'au moins 5 minutes, respecte `Retry-After` et se suspend après une réponse 401, 403, 410 ou 451 jusqu'à une revue humaine.

```powershell
.\scripts\local_archive.ps1 status
.\.venv\Scripts\python.exe -B -X utf8 -m scripts.verify_archive --out reports/data_audit --require-review-ready
```

**En ligne.** Depuis le 7 décembre 2026, le workflow [`collecte`](.github/workflows/collecte.yml) collecte aussi sur GitHub Actions, toutes les 15 minutes, en plus du collecteur principal (le poste, puis la VM depuis le 11 décembre). Il écrit l'archive dans la branche orpheline [`archive`](https://github.com/gotflo/fluxivance/tree/archive) du dépôt, et un script la réimporte dans la base locale. La variable de dépôt `COLLECTE_EN_LIGNE` sert d'interrupteur : toute autre valeur que `actif` arrête la collecte en ligne. Le workflow [`controle`](.github/workflows/controle.yml) reconstruit chaque heure une base jetable à partir de cette branche et publie l'état de G1 dans [`controle/ETAT.md`](https://github.com/gotflo/fluxivance/blob/archive/controle/ETAT.md), sans aucun poste. Le planificateur de GitHub ne tient pas la cadence de 15 minutes ([ADR 0007](docs/decisions/0007-exploitation-sans-poste.md)). Le titulaire a donc choisi une VM gratuite Oracle Cloud pour toute la plateforme : collecteur permanent, base, API et site, import horaire de la branche `archive` et revue G1 de la base. Le [guide de la VM](infra/DEPLOIEMENT_GRATUIT.md) décrit sa création, la bascule de l'archive du poste et le suivi ; la CI démarre la plateforme sur x86 et ARM64 à chaque poussée. La plateforme est en service chez Oracle depuis le 11 décembre 2026, sur une VM Micro, faute de capacité Ampere ; la collecte du poste est en pause. Depuis le même jour, un service externe lance en plus les deux workflows par l'API, pour que la copie publique reste régulière. Le [guide](infra/COLLECTE_EN_LIGNE.md) décrit le format, le déclenchement, le contrôle, l'import et l'arrêt ; l'[ADR 0005](docs/decisions/0005-collecte-en-ligne.md) consigne la décision de publier l'archive.

## Tests et recette

```powershell
.\.venv\Scripts\python.exe -m pytest tests scripts/cloud -q -rs -p no:cacheprovider
cd apps/web; npm test; npx tsc --noEmit; cd ../..
.\.venv\Scripts\python.exe tests/browser/observatoire.py --url http://127.0.0.1:8765 --out reports/observatoire
```

Les tests de base de données s'exécutent sur la base isolée `fluxivance_synthetic`, jamais sur l'archive réelle. Les parcours Playwright confrontent les chiffres affichés à l'API et vérifient qu'aucune requête ne sort vers un tiers. La CI ([`ci.yml`](.github/workflows/ci.yml)) rejoue les tests Python sur un PostgreSQL 16 éphémère, les tests et la compilation du site, ainsi que la construction des images Docker. Résultats et captures : [recette de l'observatoire](reports/observatoire/recette.md).

## Documentation

- [Cahier des charges V6.0](docs/CAHIER_DES_CHARGES.md), qui fait référence
- [Guide d'exploitation](docs/EXPLOITATION.md) et [installation sur une VM gratuite](infra/DEPLOIEMENT_GRATUIT.md)
- [Architecture](docs/ARCHITECTURE.md), [sources de données](docs/DATA_SOURCES.md), [feuille de route](docs/DEVELOPMENT_ROADMAP.md)
- [Entraînement des modèles](docs/MODEL_TRAINING.md), [spécification de l'agent](docs/AGENT_SPECIFICATION.md), [protocole de validation](docs/VALIDATION_PROTOCOL.md), [critères de recette](docs/ACCEPTANCE_CRITERIA.md)
- [Identité de marque](docs/BRAND_IDENTITY.md) et [revue design](docs/design/DESIGN_RESEARCH.md)
- [Décisions d'architecture](docs/decisions), [règles de contribution](CONTRIBUTING.md), [journal des modifications](CHANGELOG.md)

## Données, licence et attribution

Les relevés proviennent du ministère de la Santé et des Services sociaux du Québec, diffusés par [Temps aux Urgences](https://patient.quebec/donnees) sous licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr). Fluxivance est un projet indépendant, sans affiliation avec le ministère, les établissements ou Temps aux Urgences. Les données restent soumises à leur propre licence. L'attribution exacte de chaque source figure dans le [registre](config/sources.yaml).

Aucune licence n'est encore accordée sur le code : tous droits réservés, sauf mention contraire.
