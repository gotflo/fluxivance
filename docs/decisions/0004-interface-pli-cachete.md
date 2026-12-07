# ADR 0004 : interface « pli cacheté », des pistes plutôt que trois cartes

Décision du 6 décembre 2026, à la demande du titulaire, après la revue design. **Statut : appliquée, sous réserve de validation par le titulaire.** Aucun engagement, coût ni droit n’est modifié : seule la forme de l’accueil change.

## Contexte

Le cahier des charges V6.0 décrit l’accueil ainsi (§ écrans) : « Trois cartes ; présents, attente, occupation, heure de relevé, état source ». Dans sa pile technique (§ Fluxivance Insight), il mentionne aussi des « cartes de sites via coordonnées publiques (schéma local ou carte sans fond externe) ».

La revue design ([recherche design](../design/DESIGN_RESEARCH.md), § diagnostic et § 14) relève deux défauts de l’ancien tableau de bord :

- trois cartes identiques côte à côte, chacune avec une pastille « À jour », se lisent comme un palmarès ;
- la mini-carte géographique est décorative et n’ajoute aucune information lisible.

## Décision

1. **Accueil en pistes.** Une rangée par établissement, appelée piste. Chaque piste aligne :
   - l’identité et l’état de la source ;
   - la trace observée de la fenêtre, avec la zone scellée des prévisions ;
   - le dernier relevé : attente, présents, occupation, heure du relevé.

   Le contenu exigé par le cahier est entièrement présent ; seule la forme change.
2. **Ordre géographique au lieu d’une carte.** Les pistes suivent la longitude, d’ouest en est : Jonquière, Chicoutimi, La Baie. Chaque site porte un glyphe propre (●, ■, ▲), et l’ordre est annoncé en tête de page. Cet ordre ne classe jamais les sites par valeur. La mini-carte est retirée.
3. **Garde-fous conservés.** Aucune couleur de valeur (vert, orange, rouge). Aucun tri par valeur. Aucune comparaison mise en scène entre sites. Aucun fond de carte externe.

## Conséquences

- Les parcours Playwright vérifient l’ordre des pistes et l’égalité des chiffres affichés avec l’API ([recette](../../reports/observatoire/recette.md)).
- Si le titulaire tient le mot « cartes » du cahier pour contractuel, deux options restent ouvertes :
  - revenir à une présentation en cartes, en gardant l’ordre géographique et sans pastille de palmarès ;
  - ajouter, sur la fiche d’établissement, un schéma local des trois sites sans fond externe, construit à partir des coordonnées publiques déjà servies par `/api/v1/sites`.

  L’une ou l’autre est réalisable sans toucher au registre ni à l’API.

[ADR 0001](0001-developpement-pendant-g1.md) · [ADR 0002](0002-corrections-architecture.md) · [Cahier des charges](../CAHIER_DES_CHARGES.md)
