# ADR 0011 : règle des bilans à 30, 60 et 90 jours

Règle écrite le 23 décembre 2026, trois jours après la première émission et quatre semaines avant le premier bilan. Aucun coût, droit ni engagement n'est modifié : V6 demande ces bilans et de verrouiller les tolérances avant le test.

## Contexte

- Les prévisions sont scellées depuis le 20 décembre 2026 à 10 h 33 UTC : trois modèles simples affichés, LightGBM en ombre ([ADR 0009](0009-modeles-en-ombre.md)).
- V6 fixe trois objectifs internes : au moins 95 % des prévisions éligibles rapprochées sur 30 jours, 10 % d'erreur en moins que le meilleur modèle simple pour l'attente à 3 heures, et une couverture de 70 à 90 % pour les intervalles à 80 %.
- Choisir la règle après avoir vu les résultats permettrait de choisir le gagnant. Elle est donc fixée ici et dans le code (`ml/evaluation/prospective.py`).

## Décision

1. **Période.** Un bilan couvre les prévisions émises pendant 30, 60 ou 90 jours à partir de la première émission. Les bilans se recouvrent : celui à 60 jours contient les 30 premiers.
2. **Définitif ou provisoire.** Un bilan est définitif quand la dernière échéance (6 heures) et le délai de grâce (24 heures) sont passés. Avant, il porte la mention « provisoire » et ne sert à aucune décision. Les trois bilans sont donc définitifs les 20 janvier, 19 février et 21 mars 2027, après 16 h 33 UTC.
3. **Même terrain.** LightGBM et un modèle simple sont comparés sur les seules échéances où les deux ont répondu et où un relevé a été reçu. Les versions successives de LightGBM comptent comme un seul modèle, réappris régulièrement. Leur nombre est publié.
4. **Adversaire.** Pour chaque hôpital, mesure et horizon, l'adversaire est le modèle simple qui résiste le mieux sur la période. Il est choisi après coup, ce qui est sévère pour LightGBM.
5. **Verdict.** L'écart d'erreur absolue est rééchantillonné 2 000 fois par blocs de 24 échéances, avec un intervalle à 90 %. « Mieux » si tout l'intervalle est favorable, « moins bien » s'il est tout entier défavorable, « égal » sinon. Moins de 240 échéances communes : « effectif insuffisant ».
6. **Gain démontré.** Il faut les trois à la fois : verdict « mieux », au moins 240 échéances communes et une couverture de 70 à 90 %. L'objectif de 95 % de prévisions rapprochées est jugé à part, sur l'ensemble du registre comme le demande V6, et publié aussi par mesure.
7. **Publication entière.** Effectifs, abstentions et leurs motifs, échéances sans relevé, erreurs, biais, couverture et délai réel sont publiés pour toutes les combinaisons, favorables ou non.
8. **Pas de promotion automatique.** Le bilan constate. Afficher LightGBM à la place d'un modèle simple demande une décision séparée du titulaire.

## Ce qui était déjà connu

Les scores des trois premiers jours étaient visibles sur le site quand cette règle a été écrite, et l'outil a été essayé sur eux. Un seul point a changé après cet essai. Le premier texte exigeait 95 % de prévisions rapprochées pour chaque combinaison. Or le ministère publie chaque jour quelques lots sans nombre de patients : l'attente et le nombre de présents plafonnent vers 90 %, quel que soit le modèle. La condition ne disait rien des modèles et écartait d'avance 18 combinaisons sur 27. Les autres seuils n'ont pas bougé.

## Conséquences

- Avec 27 comparaisons et des intervalles à 90 %, une ou deux peuvent paraître favorables par hasard. Un gain isolé ne suffit pas à conclure.
- Toute modification de cette règle après le 20 janvier 2027 doit être datée et justifiée. Les bilans déjà publiés ne sont pas réécrits.
- La vérité de référence reste le relevé public du ministère, pas une mesure indépendante.
