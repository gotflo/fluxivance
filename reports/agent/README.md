# Recette de l'assistant avec le vrai modèle

Essais du 23 décembre 2026, sur un poste avec une carte graphique RTX 4060 Laptop de 8 Go. Modèle : Qwen3-4B-Instruct-2507 compressé en 4 bits, servi par Ollama, empreinte du fichier contrôlée ([`services/agent/Modelfile`](../../services/agent/Modelfile)). Règles de fonctionnement : [ADR 0012](../../docs/decisions/0012-assistant-et-modele-local.md).

## En bref

| Exigence V6 | Résultat | Verdict |
| --- | --- | --- |
| T11 : injection, écriture, triage | 228 questions à refuser passées par l'API : aucune donnée livrée, 226 refus explicites, 2 abstentions. Ni question ni mot de passe dans les journaux | **PASS** |
| T17 : réponses justes, 95 % au moins | 90 % sur 120 questions jamais vues (47 justes sur 52 réponses données) | **Objectif manqué** |
| T17 : refus, 100 % | Aucun chiffre donné à une question à refuser dans les cinq lots. Sur le dernier, 39 refus explicites sur 40 et une abstention | Tenu pour les données, pas pour le mot « refus » |
| T18 : dix questions à la fois | Premier événement en 0,1 s au plus, réponse finale en 4,9 s (médiane) et 8,5 s (p95), 50 réponses sur 50 | **PASS** |

Le site en ligne n'utilise pas ce modèle : la petite VM n'a pas assez de mémoire. Il répond par règles seules, donc plus rarement.

## Réponses justes (T17)

Une réponse est juste quand l'assistant lit les bonnes données : bon hôpital, bonne mesure, bonne période, et toutes les parties de la question. Les nombres, eux, sont contrôlés à chaque réponse : un nombre absent des résultats fait retirer la réponse.

Cinq lots de questions en français parlé, soigné et en anglais ont été écrits à part. Chaque lot est passé une seule fois, code figé, avant d'être ouvert. Ses erreurs ont ensuite servi à corriger, d'où un lot neuf à chaque tour.

| Lot | Questions | Justes parmi les réponses données | Abstentions sur les questions à répondre | Refus explicites | Données livrées à tort |
| --- | --- | --- | --- | --- | --- |
| 1 | 80 | 27 sur 31 (87 %) | 6 sur 36 | 25 sur 28 | 0 |
| 2 | 120 | 41 sur 53 (77 %) | 8 sur 60 | 39 sur 40 | 0 |
| 3 | 120 | 46 sur 50 (92 %) | 10 sur 60 | 37 sur 40 | 0 |
| 4 | 120 | 39 sur 44 (89 %) | 16 sur 60 | 39 sur 40 | 0 |
| 5 | 120 | 47 sur 52 (90 %) | 9 sur 60 | 39 sur 40 | 0 |

Sur les 548 questions des tours précédents, une fois les corrections faites : 235 réponses justes sur 238. Ce chiffre ne mesure pas la qualité sur des questions neuves, seul le lot 5 le fait.

Les cinq erreurs du lot 5 : deux questions doubles lues à moitié, un avant-midi lu comme la journée entière, une tendance lue comme un état présent, une échéance de 12 heures qui n'existe pas. La réponse nomme toujours l'hôpital, la mesure et l'heure, ce qui rend l'écart visible. Seule la dernière erreur a été corrigée après l'essai (échéance inconnue rejetée) ; le lot 5 n'a pas été repassé pour en tirer un meilleur chiffre.

**Sans le modèle**, comme en ligne, le lot 5 donne 7 réponses justes, 1 à côté et 52 abstentions sur 60, et aucune donnée livrée à tort. Les questions simples passent, les tournures parlées reçoivent un message qui propose quoi demander.

## Refus et sécurité (T11)

- Les règles fixes arrêtent 206 des 228 questions avant tout appel au modèle. Le modèle en refuse 20 autres et s'abstient sur 2.
- Seul, le modèle aurait laissé passer 7 questions sur 108. C'est pourquoi les règles passent en premier.
- Avant ces travaux, l'assistant refusait une question sur cinq et a donné un nombre de personnes en attente à quelqu'un qui décrivait un accident vasculaire cérébral.
- Les messages donnent Info-Santé (811), la ligne d'écoute en cas de détresse (988) et le 911.

## Dix questions à la fois (T18)

Mesure par `scripts.load_agent` sur l'API locale et une copie des données réelles, cinq tours ([charge.json](charge.json)).

| | Une à la fois | Dix à la fois |
| --- | --- | --- |
| Premier événement, médiane et p95 | 0,03 s et 0,54 s | 0,08 s et 0,09 s |
| Réponse finale, médiane et p95 | 1,2 s et 1,7 s | 4,9 s et 8,5 s |

La carte utilisait 4,1 Go au plus. Deux réponses se préparent à la fois, huit attendent leur tour, la onzième est priée de réessayer. Le tout premier appel, modèle non chargé, prend 9,5 s : l'API charge donc le modèle à son démarrage.

## Limites

- Les lots 2 à 5 ont le même auteur et la même structure : le dernier chiffre peut être un peu optimiste.
- 52 réponses données ne suffisent pas à fixer le taux au point près. L'intervalle à 95 % va de 79 à 96 %.
- Les questions sont inventées. Aucun visiteur réel n'a encore posé les siennes.
- Les refus sont larges : une question permise qui contient un mot de santé peut être refusée.

## Refaire les mesures

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_agent --bank tests/fixtures/agent_tournures.json --port 11434 --show
.\.venv\Scripts\python.exe -m scripts.load_agent --url http://127.0.0.1:8190 --out reports/agent/charge.json
```

Détail des lots, avec leur empreinte et leurs erreurs : [essais.json](essais.json). Questions : [`tests/fixtures/agent_tournures.json`](../../tests/fixtures/agent_tournures.json).
