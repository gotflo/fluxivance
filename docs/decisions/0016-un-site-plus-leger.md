# ADR 0016 : un site plus léger

Décision du 31 décembre 2026. **Statut : appliquée.** Elle complète l'[ADR 0013](0013-un-site-pour-tout-le-monde.md). Aucun coût, droit ni engagement n'est modifié.

## Contexte

Le site est public depuis le 30 décembre. Relu écran par écran, il demandait encore trop d'efforts :

- trop de texte : 403 mots sur l'accueil d'un téléphone, 696 sur la page technique ;
- cinq pages au menu, dont une pour les prévisions, séparée de l'hôpital qu'elles concernent ;
- des réglages dès l'accueil (période, densité, tableau) avant même les chiffres ;
- une recherche au clavier que rien n'annonçait et qui doublait le menu ;
- des liens qui oubliaient la mesure choisie, et un retour en arrière qui ramenait en haut de la page.

## Décision

1. **Quatre pages au menu** : Accueil, Habitudes, Fiabilité, Poser une question. Les prévisions sont sur la page de chaque hôpital, à côté de la courbe. Les anciennes adresses mènent au bon endroit.
2. **L'accueil n'a plus de réglage.** Une ligne par hôpital, toujours d'ouest en est : en attente, présents, civières, prévu ensuite, courbe des 24 heures.
3. **Un mot simple plutôt qu'un terme, une phrase plutôt qu'un paragraphe.** « À 4 près » remplace une phrase sur l'erreur moyenne. « Prévu » et « Arrivé » remplacent la fiche scellée.
4. **Tout est relié.** La mesure et l'hôpital choisis suivent d'une page à l'autre. Une réponse de l'assistant mène à l'hôpital dont elle parle. Retour ramène à la même hauteur de lecture.
5. **La recherche `Ctrl+K` disparaît**, avec les réglages d'affichage de l'accueil.
6. **L'assistant parle comme le site** : réponses courtes, l'heure dite une seule fois, 911 et 811 en premier quand la question touche à la santé.

## Ce qui ne change pas

- L'API et le registre : rien n'est retiré. Les exports CSV gagnent seulement un nom de fichier clair et s'ouvrent avec les bons accents dans un tableur.
- La preuve complète, avec les mêmes contrôles et le même calcul à refaire. Elle est repliée.
- Aucun classement d'hôpitaux, aucune couleur qui juge, « n. d. » pour un chiffre absent.
- Bleu nuit, turquoise, Poppins et le logo.

## Conséquences

| Écran | Mots avant | Mots après |
| --- | --- | --- |
| Accueil | 417 | 155 |
| Fiabilité | 172 | 114 |
| Fonctionnement technique | 696 | 274 |
| À propos | 270 | 195 |
| Un hôpital, avec ses prévisions | 218 sur deux pages | 183 sur une seule |

Comptés sur ordinateur le 31 décembre, sans le menu ni le pied de page. Ils varient un peu avec les chiffres du moment.

Une information nouvelle entre dans une page existante, repliée si elle est technique. Une cinquième page au menu demanderait une nouvelle décision.
