# ADR 0012 : ce que le modèle local a le droit de décider

Décision du 23 décembre 2026, après l'essai du vrai modèle Qwen3-4B-Instruct-2507. Elle remplace le point 3 de l'[ADR 0002](0002-corrections-architecture.md). Aucun coût, droit ni engagement n'est modifié.

## Contexte

- Le téléchargement du modèle (2,5 Go, licence Apache 2.0) a été autorisé par le titulaire le 23 décembre.
- L'ancien assistant devinait l'intention par mots-clés, et le modèle ne choisissait qu'à l'intérieur de cette intention. Sur 40 questions jamais vues, il répondait juste une fois sur trois. Le modèle inventait des identifiants d'hôpitaux et provoquait des erreurs.
- Surtout, il ne refusait qu'une question à refuser sur cinq. Il a donné un nombre de personnes en attente à quelqu'un qui décrivait un accident vasculaire cérébral.
- Quand le modèle se trompe de tri, il en est sûr à 99,9 %. Sa confiance ne peut donc pas servir d'alerte.

## Décision

1. **Les refus passent en premier, par règles fixes.** Santé, déplacement vers un hôpital, écriture, consignes cachées, code : la réponse part avant toute lecture de la base et tout appel au modèle. Le modèle peut ajouter un refus, jamais en lever un.
2. **Sans modèle, tout comprendre ou s'abstenir.** La lecture déterministe ne répond que si chaque mot de la question est connu et si la question est simple. Un seul mot inconnu suffit pour s'abstenir. C'est le mode du site en ligne : la petite VM n'a pas la mémoire pour le modèle.
3. **Avec le modèle, deux demandes.** Il trie d'abord la question avec un seul mot d'une liste fermée. Puis il choisit une lecture parmi celles que ce tri permet. Un tri hors liste est traité comme un détournement, donc refusé.
4. **Le code garde la main.** Le modèle ne voit aucune donnée et n'écrit ni chiffre, ni date, ni identifiant. Les hôpitaux nommés, les mesures, les périodes et les échéances sont lus dans la question par le code. En cas de désaccord, l'assistant s'abstient.
5. **Le texte vient des lectures.** Chaque réponse nomme l'hôpital, la mesure et l'heure du relevé. Tout nombre doit figurer dans les résultats, sinon la réponse est retirée.
6. **Une file courte.** Deux réponses à la fois, huit en attente quinze secondes au plus, puis « Assistant occupé ».
7. **Une aide humaine partout.** Les refus de santé et les abstentions donnent le 811, le 988 et le 911.

## Écarté

- **Faire relire la réponse par le modèle.** Essayé sur 120 cas : il laisse passer 17 erreurs sur 30 et bloque 17 bonnes réponses sur 90.
- **Laisser le modèle écrire les dates.** Il se trompe d'année.
- **Entraîner le modèle (LoRA).** Le cahier V6 le réserve à un défaut mesuré, avec un jeu distinct. Les règles ont corrigé l'essentiel.

## Conséquences

- L'assistant s'abstient plus souvent, surtout en ligne. C'est voulu : une réponse absente vaut mieux qu'une réponse à côté.
- Les règles de refus sont larges : une question permise qui parle d'un genou ou d'un script est refusée.
- Une tournure mal comprise s'ajoute aux questions de recette ([`tests/fixtures/agent_tournures.json`](../../tests/fixtures/agent_tournures.json)) avant d'être corrigée.

Résultats : [recette de l'assistant](../../reports/agent/README.md).
