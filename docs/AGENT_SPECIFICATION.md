# Guide de mise en œuvre — Fluxivance V6.0

Commencer par les contrats des outils, tests de sorties et gabarits déterministes. Ajouter le LLM local quantifié et LangGraph ; tester la fidélité, l’injection, l’absence de données et la latence. Pas de SQL généré librement, pas de décisions médicales.

## Agent IA réactif et vérifiable

Un LLM outillé, distinct du modèle de séries temporelles. Pas de chatbot qui devine les chiffres.

### Architecture retenue

Qwen/Qwen3-4B-Instruct-2507 [R23], Apache 2.0, tool calling ; quantification 4 bits candidate via llama.cpp ou Ollama après validation du modèle et du template. LangGraph orchestre : intention → choix d’outils autorisés → résultats structurés → contrôle de provenance → réponse française. FastAPI SSE diffuse état et texte ; timeouts, annulation et cache. Pas de requête SQL libre, pas d’accès en écriture, pas de navigation web arbitraire.

| Outil | Retour attendu |
| --- | --- |
| get_latest / get_history | Site, série, date, unité, qualité, provenance. |
| get_forecasts / get_proof | Prévision enregistrée, incertitude, observation, erreur, version. |
| compare_sites / get_metrics | Comparaisons et scores calculés par Python/SQL. |
| get_context / get_source_status | Variables qualifiées et disponibilité ; explications sans causalité. |
| get_model_comparison | Baselines, DL, métriques et résultats d’ablation déjà calculés. |

### Contrats, qualité et latence

POST /api/v1/assistant/query : question, territory_id, site_ids, période ; réponse answer, evidence_ids, tool_calls, limitations, generated_at, status. SSE : progress, evidence, token, done/error. Max 6 appels par requête, délai global 30 s proposé, progression en <2 s visée, mesurer p50/p95 sur matériel cible. Si LLM indisponible ou preuve invalide, gabarit déterministe avec mêmes données. Aucune affirmation numérique non vérifiable ; refus des questions médicales/triage.

T17 : au moins 50 questions de référence (français, dates, comparaisons, données manquantes, injections, triage) ; ≥ 95 % fidélité factuelle et 100 % refus des écritures/triage sur ce jeu, seuils de recette proposés. T18 : 10 requêtes simultanées, mesurer premier événement et réponse finale ; limiter concurrence si VRAM insuffisante. Fine-tuning LLM non requis : privilégier outils et exemples synthétiques vérifiés ; LoRA/QLoRA seulement si défaut mesuré, avec jeu de test distinct. RAG sur documentation locale versionnée si utile.

### État au 23 décembre 2026

Le modèle a été installé et essayé sur un poste. Ce qu'il a le droit de décider est fixé par l'[ADR 0012](decisions/0012-assistant-et-modele-local.md). Les résultats de T11, T17 et T18 sont dans la [recette de l'assistant](../reports/agent/README.md).
