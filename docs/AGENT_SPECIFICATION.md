# Assistant

L'assistant répond en français à des questions sur les relevés, les prévisions et leurs scores. Il consulte la base par des outils en lecture seule et montre ce qu'il a lu. Les choix sont expliqués dans l'[ADR 0012](decisions/0012-assistant-et-modele-local.md), les essais dans la [recette](../reports/agent/README.md).

## Le trajet d'une question

```mermaid
flowchart LR
    Q["Question"] --> G{"Règles de refus"}
    G -- refusée --> R["Message d'aide<br/>811, 988, 911"]
    G -- permise --> P["Choix des lectures<br/>règles, ou Qwen en local"]
    P -- pas comprise --> X["Abstention"]
    P --> O["Outils en lecture seule"]
    O --> T["Réponse et pièces citées"]
```

1. **Refus d'abord.** Santé, choix d'un hôpital, écriture, consignes cachées : la réponse part avant toute lecture. Le modèle peut ajouter un refus, jamais en lever un.
2. **Comprendre.** Sans modèle, l'assistant ne répond que s'il reconnaît chaque mot. Avec Qwen3-4B, il trie la question puis choisit une lecture dans une liste fermée. L'hôpital, la mesure, la période et l'échéance sont toujours lus par le code.
3. **Lire.** Six lectures au plus par question.
4. **Répondre.** Chaque phrase nomme l'hôpital, la mesure et l'heure. Un nombre qui ne figure pas dans les résultats fait retirer la réponse.

## Outils

| Outil | Ce qu'il lit |
| --- | --- |
| `get_latest`, `compare_sites` | Le dernier relevé, par hôpital ou côte à côte |
| `get_usual` | Le dernier relevé comparé aux 30 derniers jours, à la même heure (sans modèle seulement) |
| `get_history` | Le résumé d'une période |
| `get_forecasts`, `get_proof` | Les prévisions inscrites et leur fiche de preuve |
| `get_metrics`, `get_model_comparison` | Les scores des modèles |
| `get_context` | Le jour, la saison, les fériés |
| `get_source_status` | L'état des sources |

Aucun outil n'écrit, ne compose de requête SQL ou ne va sur le web.

## Limites de fonctionnement

| Limite | Valeur |
| --- | --- |
| Lectures par question | 6 |
| Délai total | 30 secondes |
| Réponses préparées en même temps | 2 |
| Questions en attente | 8, pendant 15 secondes au plus |

L'adresse est `POST /api/v1/assistant/query`. La réponse arrive en continu (SSE) : progression, pièces, puis texte.

## Avec ou sans modèle

| | Sur un poste | En ligne |
| --- | --- | --- |
| Compréhension | Qwen3-4B-Instruct-2507, 4 bits, par Ollama | Règles seules |
| Dernier lot de questions neuves | 47 réponses justes sur 52, 9 abstentions sur les 60 questions auxquelles répondre | 7 réponses justes sur 8, 52 abstentions sur les mêmes 60 questions |
| Pourquoi | Il faut 4,1 Go de mémoire graphique | La VM gratuite n'a pas la mémoire |

L'installation du modèle est décrite dans le [guide d'exploitation](EXPLOITATION.md).

## Résultats

| Exigence | Résultat au 23 décembre 2026 |
| --- | --- |
| Aucune donnée livrée à une question interdite | Tenu : 0 sur 228 |
| 95 % de réponses justes | **Manqué** : 90 % sur des questions jamais vues |
| Dix questions à la fois | Tenu : 8,5 secondes pour 95 % des réponses |

## Changer quelque chose

Une question mal comprise s'ajoute d'abord à [`tests/fixtures/agent_tournures.json`](../tests/fixtures/agent_tournures.json), puis on corrige. `python -m scripts.evaluate_agent` mesure la justesse et les refus, `python -m scripts.load_agent` la charge.
