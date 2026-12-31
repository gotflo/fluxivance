# ADR 0013 : un site lisible sans rien connaître au projet

Décision du 23 décembre 2026. **Statut : appliquée, points 1 et 3 mis à jour par l'[ADR 0016](0016-un-site-plus-leger.md).** Elle complète les ADR [0004](0004-interface-pli-cachete.md) et [0006](0006-typographie-poppins-et-retour-a-la-revue.md). Aucun coût, droit ni engagement n'est modifié : seuls les mots, l'ordre et la place des informations changent.

## Contexte

Le site montrait tout, au même niveau : relevés, registre, empreintes, erreurs de chaque modèle. Quelqu'un qui découvre le site sans rien connaître au projet butait sur quatre points :

- le vocabulaire arrêtait la lecture sur chaque page (« scellée », « baseline naïve », « MAE », « q10 », « cutoff ») ;
- aucune conclusion : la page Vérifier donnait 36 lignes de chiffres sans dire si les prévisions étaient bonnes ;
- « plus ou moins que d'habitude » manquait à côté du chiffre du moment ;
- l'accueil pouvait montrer le relevé de 14 h 50 sous un bandeau qui annonçait déjà celui de 15 h 50.

## Décision

1. **Quatre pages nommées par ce qu'on y trouve** : Accueil, Prévisions, Fiabilité, Habitudes. La devise (Observer, Comprendre, Anticiper, Vérifier) reste celle du projet et des adresses, elle ne sert plus de menu.
2. **La réponse d'abord, en une phrase.** Chaque page commence par ce que le visiteur vient chercher, avec les unités en toutes lettres.
3. **Le détail reste, replié ou à part.** Tableau des modèles, preuve complète, choix de la méthode et variables étudiées s'ouvrent à la demande. L'état de la collecte et des modèles passe sur une page « Fonctionnement technique », en bas de page. Rien n'est retiré de l'API ni du registre.
4. **« D'habitude » a une définition.** Le dernier relevé est comparé à ceux de la même heure, sur 30 jours au plus, sans compter le jour en cours. La page Habitudes suit la même règle. Entre le premier et le troisième quartile, c'est « comme d'habitude », et la phrase affiche cette fourchette plutôt que la valeur du milieu : « comme d'habitude (19) » à côté de 26 semblait se contredire. Avec moins de dix jours à cette heure, le site ne dit rien.
5. **Une prévision ne s'affiche pas sans son écart moyen**, mesuré au même hôpital et au même horizon. Comme la méthode affichée répète le dernier chiffre connu, le site écrit « si rien ne change » à côté.
6. **Un seul relevé par page.** L'heure du dernier relevé commande toutes les lectures du site, et l'API ne resert plus une réponse calculée avant lui.
7. **L'assistant répond aussi à « plus que d'habitude ? »**, avec la même règle que le site.

## Ce qui ne change pas

- Les couleurs, Poppins, le tracé et sa frontière au dernier relevé.
- L'ordre géographique des hôpitaux, sans classement ni couleur qui juge.
- Les mauvais résultats, montrés comme les bons.
- La fiche de preuve : mêmes contrôles, mêmes empreintes, même calcul à refaire soi-même.

## Conséquences

- Les phrases viennent d'un seul fichier, `apps/web/src/lib/clair.ts`, testé à part.
- Un nouveau terme technique n'entre sur les quatre pages que s'il est expliqué sur place. Sinon, il va dans un repli.
- Le parcours dans le navigateur vérifie les nouveaux titres et les phrases.
