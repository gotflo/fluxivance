# Journal des modifications

Une entrée par commit, du plus récent au plus ancien. La date est celle du commit, en heure de l'Est (America/Toronto). Quand un commit regroupe des travaux menés sur plusieurs jours, la période est indiquée. Les décisions qui encadrent ces changements sont consignées dans [`docs/decisions`](docs/decisions).

## 2 janvier 2027

### Suivre les modèles sans MLflow

- Décision 0014 acceptée : les manifestes des modèles et la table `model_registry` gardent déjà ce qu'il faut pour refaire un modèle ou revenir en arrière.

### Corriger l'échec des tests sur le port 443

- Cause trouvée : certaines machines de GitHub ont déjà un programme à elles, `outbound-proxy`, sur l'adresse 127.0.0.2 et le port 443. Le site d'essai, qui écoutait sur toutes les adresses, ne pouvait pas démarrer. Il se limite maintenant à 127.0.0.1.
- Les tests vérifient à part que le site public écoute toujours partout, aux ports 80 et 443. Rien ne change pour le site en ligne.

### Mesurer l'intérêt d'importer les archives historiques

- Nouvelle étude `ml.evaluation.usual_range` : la fourchette « d'habitude » du site contient bien un relevé sur deux avec 30 jours. Deux mois font un peu mieux, cinq mois pas davantage.
- Décision 0017 : les archives historiques restent hors de la base. L'exigence F04 et le contenu du jalon G2 sont faits.
- Port 443 : six essais de suite réussis sur les deux machines de test, l'échec ne s'est pas reproduit. Les trois échecs du 31 décembre portaient sur neuf essais et non dix.

### Chercher qui occupe le port 443 pendant les tests

- L'étape HTTPS des tests échoue parfois depuis le 31 décembre, parce que le port 443 est déjà pris sur la machine de GitHub. Elle affiche maintenant le programme qui l'occupe.

## 31 décembre 2026

### Corriger deux détails de l'accueil

- Tablette et fenêtre moyenne : l'heure de la prévision n'est plus écrite deux fois.
- Pendant le chargement, l'accueil fait patienter au lieu d'afficher « pas de prévision ». Si la lecture échoue, il affiche « n. d. ». Le parcours dans le navigateur le vérifie.

### Mettre en ligne le site plus léger

En ligne depuis 22 h 00 UTC. Travaux du 31 décembre, de 21 h 44 à 22 h 15 UTC.

- La nouvelle version est en service. Les contrôles faits sur le vrai site sont dans la recette.
- Captures du README refaites sur le site en ligne, avec les chiffres du jour.

### Alléger le site

Travaux du 31 décembre, de 19 h 26 à 21 h 05 UTC. Décision 0016.

- Quatre pages au menu au lieu de cinq. Les prévisions sont maintenant sur la page de chaque hôpital, à côté de la courbe. Les anciennes adresses mènent au bon endroit.
- Accueil sans réglage : une ligne par hôpital, avec l'attente, les présents, les civières, la suite prévue et la courbe des 24 heures. Deux fois et demie moins de texte.
- Mots plus simples partout, y compris dans les réponses de l'assistant et les messages d'erreur. Un besoin de santé renvoie d'abord au 911 et au 811.
- La mesure et l'hôpital choisis suivent d'une page à l'autre. Retour ramène à la même hauteur de lecture.
- Nouvelle présentation : bandeau bleu nuit, une grande carte pour l'essentiel, boutons en pilule, liens plus faciles à toucher sur téléphone.
- Exports CSV : nom de fichier clair, et accents corrects dans un tableur.
- Retirés : la recherche `Ctrl+K`, les réglages d'affichage de l'accueil et cinq fichiers devenus inutiles.
- Le parcours dans le navigateur est réécrit pour ces écrans. Il essaie aussi les pannes 429 et 503, le clavier et le retour en arrière.

### Accepter G4 et G5

- G4 accepté avec une réserve sur la charge, G5 avec son objectif de 95 % toujours manqué. Décision 0015.
- Droits sur le code précisés : aucune licence accordée, tous droits réservés.

### Corriger une erreur de l'assistant et mettre à jour les outils d'étude

Travaux du 30 décembre, de 18 h 30 à 20 h 30 UTC.

- Une question très imbriquée est refusée proprement au lieu de provoquer une erreur 500. Les refus ne recopient plus le texte reçu.
- Outils d'étude des modèles neuronaux : PyTorch 2.13.0, filelock 4.3.0 et setuptools 84.1.0, qui corrigent des failles publiées. Les résultats publiés sont retrouvés avec ces versions.
- README : TimesFM 2.5 fait mieux dans 33 cas sur 45 et non 34, avec le même nombre de tirages que LightGBM. Le rapport du 12 décembre explique cet écart.

## 30 décembre 2026

### Ouvrir le site au public

En ligne depuis 17 h 10 UTC, en version d'essai. Travaux du 30 décembre, de 17 h 03 à 17 h 30 UTC.

- Le site est ouvert en HTTPS, à une adresse gratuite. Il demande toujours aux moteurs de recherche de ne pas l'indexer.
- La version renforcée est en service : recette, attaques rejouées et contrôle depuis l'extérieur réussis, résultats dans la recette.
- Un redémarrage complet de la machine a été essayé : le site, la collecte et le pare-feu reviennent seuls.
- Un réglage inconnu des navigateurs est retiré d'un en-tête. Il partira avec la prochaine mise en ligne.

### Renforcer la sécurité avant l'ouverture

Travaux du 30 décembre, de 15 h 57 à 16 h 30 UTC, après une relecture de sécurité du projet entier.

- Correction d'une faille grave : une adresse piégée pouvait faire afficher de faux chiffres à tous les visiteurs pendant une minute. Elle passait aussi par le serveur web. Le site n'était pas encore ouvert.
- Un seul visiteur ne peut plus bloquer le site. Une lecture compte selon le travail qu'elle demande, les gros calculs passent un par un, et chaque visiteur a un nombre limité de demandes en cours.
- Les bilans sont calculés par la base, avec les mêmes résultats, sans charger tout le registre en mémoire.
- Le site public n'accepte que des lectures et de courtes questions à l'assistant. Il coupe les connexions qui traînent et n'annonce plus ses logiciels.
- Les journaux, la mémoire et le nombre de processus de chaque service sont bornés. L'API n'a plus accès à Internet.
- Nouveaux scripts `harden_vm.sh` et `firewall.sh` : SSH réservé à un compte, par clé, et connexions limitées par adresse.
- Actions GitHub et paquets Python vérifiés par leur empreinte. Politique de sécurité ajoutée (`SECURITY.md`).
- La CI rejoue les adresses piégées, les envois trop longs et les calculs répétés.

### Préparer l'ouverture du site au public

En ligne depuis 15 h 23 UTC, le site reste privé. Travaux du 30 décembre, de 15 h 04 à 15 h 13 UTC.

- Correction du profil public avant son premier usage : l'administration et la documentation de l'API auraient répondu sur Internet au lieu d'être refusées. Treize façons d'y accéder ont été essayées et refusées, la CI en rejoue dix.
- Le site public garde l'accès de l'opérateur à la même adresse, laisse partir le flux de l'assistant sans attendre et ne note plus l'adresse des visiteurs en cas de panne.
- Nouvelle page « À propos et vie privée » : à quoi sert le site, à quoi il ne sert pas, ce qu'il garde de ses visiteurs.
- Un lien partagé montre une image avec le logo et le titre du site.
- Nouveau contrôle `scripts/cloud/check_public.sh`, lancé aussi par la CI avec un certificat local. Guide d'ouverture réécrit.
- La mise en ligne de la limite par visiteur est notée dans la recette.

### Compter les lectures par visiteur

Travaux du 30 décembre, de 1 h 00 à 1 h 09 UTC.

- La limite de 600 lectures par minute était partagée entre tous les visiteurs du site. Chacun a maintenant la sienne : un visiteur trop gourmand ne bloque plus les autres.
- L'adresse du visiteur est celle que le serveur web a vue. Une adresse inventée par le visiteur est ignorée.
- Correction : le compteur n'oubliait jamais un visiteur et sa mémoire aurait grossi sans fin. Il oublie après deux minutes environ.
- 18 tests ajoutés, et un contrôle sur la vraie plateforme à chaque passage de la CI. En ligne depuis le 30 décembre à 15 h 00 UTC.

## 29 décembre 2026

### Noter la mise en ligne des listes allégées

Travaux du 29 décembre, de 18 h 35 à 18 h 49 UTC.

- La version `6b4a9f5` est en ligne depuis 18 h 43 UTC. Registre intact, contrôle de la plateforme et parcours du site réussis.
- Avec 50 lecteurs au même instant, la cible d'une seconde est tenue dans 11 séries sur 12, contre 5 sur 12 avec l'ancienne liste.
- Recette, suivi, jalons, décision 0003 et README mis à jour.

### Alléger les listes de prévisions

Travaux du 29 décembre, de 18 h 20 à 18 h 31 UTC.

- Le site demande des listes sans empreintes ni détails internes : 17 Ko au lieu de 45 pour 462 prévisions, et deux fois moins de calcul par réponse. La réponse complète de l'API ne change pas, la fiche de preuve non plus.
- Correction : quand la source ne publie plus, la case « Montrer aussi les prévisions passées » n'affichait rien. Elle les montre à nouveau.
- Pas encore en ligne : l'effet avec 50 lecteurs reste à mesurer sur la VM.
- Tests : suite complète, 276 réussis, 1 sauté ; site 24 sur 24 ; parcours dans le navigateur réussi sur une copie de la nuit.

### Publier l'adaptation de Chronos-2

Travaux du 29 décembre, de 18 h 00 à 18 h 25 UTC.

- Chronos-2 adapté aux urgences du Québec se trompe moins que Chronos-2 tel quel : 4,7 % d'erreur en moins au test, 2,8 % sur les relevés reçus, aucun cas moins bon.
- Il ne dépasse pas assez LightGBM : la moyenne des deux gagne 1,1 % au test, pour 2 % demandés par la règle. Rien ne change sur le site.
- Proposition de décision 0014 : suivre les modèles avec les manifestes déjà en place, sans MLflow. Elle attend une confirmation.
- Documents mis à jour : modèles, jalons, suivi des exigences, architecture et README.
- Tests : suite complète, 276 réussis, 1 sauté.

### Préparer l'adaptation de Chronos-2 et simplifier le réapprentissage

Travaux du 29 décembre, de 17 h 20 à 18 h 00 UTC.

- L'étude d'adaptation de Chronos-2 (méthode LoRA) est écrite, avec sa règle de décision, avant toute lecture de ses résultats.
- LightGBM a été réappris sur les données jusqu'au 29 décembre et copié sur la VM, toujours en ombre. Un essai arrêté au 25 décembre fait jeu égal avec l'ancien modèle sur les quatre jours suivants.
- Nouvelle commande `scripts/reapprendre.ps1` : elle importe, contrôle, apprend et copie, et s'arrête à la première anomalie.
- Correction : après son apprentissage, Chronos-2 restait en mode apprentissage et répondait en partie au hasard. Un contrôle du rechargement l'a montré.
- Correction dans les guides : la commande de contrôle de l'archive et celle d'installation des modèles neuronaux échouaient.
- Tests : suite complète, 276 réussis, 1 sauté, dont 14 nouveaux.

### Dessiner l'architecture dans un schéma animé

Travaux du 29 décembre, de 17 h 25 à 18 h 00 UTC.

- Le README et la page d'architecture montrent un même schéma, dessiné aux couleurs du projet. Une lumière y suit un relevé de la source jusqu'au site. Il remplace deux schémas générés.
- Chaque mention a été comparée au code : cadences, format, comptes de la base, ajout seulement, copie de nuit.
- La page d'architecture montre aussi l'écran « Fonctionnement technique ».
- Contrôles : schéma regardé sur fond clair et sombre, à la largeur d'une page GitHub, et à six instants de l'animation.

## 23 décembre 2026

### Essayer d'apprendre de toutes les urgences du Québec

Travaux du 23 décembre à 23 h 50 au 24 décembre à 0 h 50 UTC.

- La version `a518121` est en service sur la VM depuis 23 h 52 UTC : recette réussie, registre identique, une minute et demie de coupure environ.
- Étude : LightGBM appris sur les 109 urgences qui ont des données dans les archives, puis jugé sur les trois hôpitaux suivis. Règle de décision écrite avant le calcul.
- Résultat : non retenu. La meilleure recette, une moyenne avec le modèle de service, réduit l'erreur de 1,1 % au test et de 0,7 % sur les relevés reçus du 13 au 23 décembre. Il en fallait 2.
- Le rejeu peut comparer plusieurs modèles sur les mêmes contextes. Il redonne exactement les 27 erreurs du 20 décembre.
- Tests : suite complète, 262 réussis, 1 sauté, dont 13 nouveaux.

### Dire « d'habitude » avec une fourchette

Travaux du 23 décembre, de 22 h 14 à 22 h 28 UTC.

- La version `b1143db` est en service sur la VM depuis 22 h 14 UTC : recette et parcours dans le navigateur réussis, registre identique, 1 min 51 s de coupure.
- Constat sur le site en service : « 26 attendent un médecin, comme d'habitude (19 à cette heure) » était juste, mais semblait se contredire. Le site affiche maintenant la fourchette : « entre 17 et 30 à cette heure » dans cet exemple.
- L'assistant donne la même fourchette que le site. Les bornes sont des nombres entiers qui suivent exactement le verdict.
- L'infobulle des profils est écrite en mots courants, sans « P25 à P75 ».
- Tests : suite complète, 249 réussis, 1 sauté ; site, 24 réussis ; parcours dans le navigateur, 15 contrôles réussis ; phrases contrôlées de 320 à 1280 px.

### Adopter le nouveau logo, la feuille ouverte

Travaux du 23 décembre, de 21 h 56 à 22 h 00 UTC.

- Nouveau logo : une feuille ouverte, à gauche ce qui est observé, à droite ce qui est annoncé, traversée par la même courbe. Les couleurs ne changent pas.
- Il remplace l'ancien dans l'en-tête et dans l'onglet du navigateur. La charte l'explique, les captures du README sont reprises.
- Contrôles : 24 tests du site et 15 contrôles dans le navigateur réussis ; logo regardé de 16 à 360 px, en clair, en sombre et sur téléphone.

### Simplifier le site, ranger la documentation et montrer des captures

Travaux du 23 décembre, de 20 h 36 à 21 h 52 UTC.

- La version `daaedbb` est en service sur la VM depuis 20 h 36 UTC : recette réussie, registre identique, onze questions d'essai.
- Site : quatre pages aux noms courants (Accueil, Prévisions, Fiabilité, Habitudes), la réponse d'abord, le détail technique replié ou sur une page à part (ADR 0013).
- Chaque hôpital dit maintenant s'il y a plus ou moins de monde que d'habitude à cette heure, et chaque prévision affiche son écart moyen.
- La page Fiabilité répond en une phrase, puis en un petit tableau. Le tableau complet des modèles s'ouvre à la demande.
- Une preuve se lit d'abord en deux phrases. Les contrôles et les empreintes restent plus bas, inchangés.
- L'assistant répond à « plus de monde que d'habitude ? » et comprend « ce soir vers 9 h ».
- Correction : l'accueil pouvait montrer un relevé plus ancien que l'heure annoncée en haut de page, une à deux minutes par heure. L'API ne ressert plus une réponse calculée avant le dernier relevé.
- Correction : l'accueil écrivait toujours « Cette nuit », quelle que soit l'heure.
- Correction : la fiche de preuve demandait de comparer l'empreinte du fichier téléchargé, ce qui ne pouvait pas marcher. Elle dit maintenant ce que l'empreinte résume et quel programme refait le calcul.
- README refait, avec des captures réelles et un script pour les reprendre. Index de la documentation, et documents d'architecture, de modèles et de sources réécrits.
- Fichiers retirés : journaux et reçus d'essais du début du projet, critères d'acceptation repris par le suivi des exigences. Ils restent dans l'historique de Git.
- Tests : 3 nouveaux pour Python, 5 pour le site. Suite complète : 249 réussis, 1 sauté ; site : 24 réussis ; parcours dans le navigateur : 15 contrôles réussis, de 320 à 1500 px.

### Essayer l'assistant avec le vrai modèle et durcir ses refus

Travaux du 23 décembre, de 19 h 10 à 20 h 30 UTC.

- Modèle Qwen3-4B-Instruct-2507 installé sur le poste, empreinte contrôlée. Recette d'installation dans le guide d'exploitation.
- Constat de départ : l'assistant répondait juste une fois sur trois, ne refusait qu'une question à refuser sur cinq, et le modèle inventait des identifiants d'hôpitaux.
- Les refus (santé, déplacement, écriture, consignes cachées) passent maintenant par des règles fixes, avant toute lecture. Le modèle peut en ajouter, jamais en lever.
- Sans modèle, comme en ligne, l'assistant ne répond que s'il comprend chaque mot. Sinon il le dit et propose quoi demander.
- Avec le modèle, le code lit lui-même les hôpitaux, les dates et les échéances, et vérifie chaque choix. Nouvelle décision : ADR 0012.
- Réponses plus courtes : une phrase par hôpital, le modèle de référence au lieu des six premières lignes venues, prochain jour férié.
- Les messages de santé donnent aussi la ligne d'écoute 988.
- Dix questions à la fois : file d'attente courte, réponse en 8,5 s au p95. 228 questions à refuser : aucune donnée livrée.
- Objectif manqué : 90 % de réponses justes sur 120 questions jamais vues, pour 95 % visés. Les cinq essais sont publiés, erreurs comprises (`reports/agent`).
- Outils : `scripts.evaluate_agent` (justesse et refus) et `scripts.load_agent` (charge), avec 668 questions de recette.
- Tests : 11 nouveaux. Suite complète : 246 réussis, 1 sauté.

### Refaire les prévisions depuis le brut et fixer la règle des bilans

Travaux du 23 décembre, de 18 h 31 à 19 h 05 UTC.

- La version `1c33c73` est en service sur la VM depuis 18 h 38 UTC : recette et parcours dans le navigateur réussis, registre intact, 70 s de coupure.
- Charge T10 en service : 0,9 à 1,2 s pour 50 lecteurs simultanés d'une adresse lue dans la minute, 1,1 à 2,1 s pour une adresse neuve, plus une série à 6,2 s non expliquée. Un lecteur seul attend 0,04 à 0,21 s. La cible de 1 s n'est pas tenue partout.
- `scripts.reconstruct_forecasts` (F23) : refait chaque prévision à partir des captures brutes et compare valeurs et empreintes. Sur le registre réel : 7 128 prévisions et 11 808 évaluations identiques.
- `ml.evaluation.prospective` (F19) : bilan à 30, 60 et 90 jours, par hôpital, mesure et horizon, avec effectifs, abstentions, erreurs, couverture et délai réel.
- ADR 0011 : règle de jugement écrite avant le premier bilan. Bilans définitifs les 20 janvier, 19 février et 21 mars 2027, 24 heures après la dernière échéance.
- Le calcul des empreintes et du contexte est partagé entre l'émission et la reconstitution, sans changement de résultat.
- Le parcours de navigateur attend que le champ de recherche soit prêt avant de taper.
- Tests : 21 nouveaux. Suite complète : 235 réussis, 1 sauté.

### Chronométrer la reprise, corriger l'erreur 503 et trancher météo et alerte

Travaux du 23 décembre, de 14 h 40 à 18 h 27 UTC.

- Constat : une lecture a répondu 503 sur le site en service. L'API rouvrait sa connexion à la base après chaque pause, et la petite VM bridée par l'hébergeur dépassait trois secondes.
- L'API garde une connexion ouverte et sert la réponse précédente pendant une minute au plus, le temps qu'une seule tâche la recalcule. Le site demande des périodes arrondies à dix minutes, pour que des lecteurs proches partagent la même réponse.
- Reprise complète sur une VM neuve, créée puis supprimée : 30 min 32 s pour un objectif de 4 heures, registre identique, aucun relevé perdu. Le guide envoie désormais le lot en un seul fichier : 41 s au lieu de près de 14 minutes.
- Pannes provoquées sur cette VM (API, base, prévisions, modèle abîmé, redémarrage forcé) : tout revient seul, registre intact. Base arrêtée pendant 60 lectures : aucune erreur, contre une avant la correction.
- Charge T10 sur cette VM : 0,7 à 0,9 s quand l'adresse a été lue dans la minute, cible tenue. Encore 0,7 à 1,3 s pour une adresse jamais lue.
- Nouveau guide d'exploitation : contrôles de routine, pannes courantes, dates à ne pas manquer.
- Ablations de LightGBM (F18) : sans le calendrier, l'erreur monte de 6 %. Les retards longs, les deux autres hôpitaux et la météo ne se distinguent pas du hasard d'apprentissage.
- Météo (F08) : pas de connecteur en service. Un cas mieux, 25 égaux et un moins bien sur 27.
- Alerte de dépassement (F21) : désactivée partout. Une combinaison sur neuf remplit la règle, et elle n'annonce aucun dépassement d'avance.
- Règles écrites avant le calcul, résultats négatifs conservés, décision dans l'ADR 0010.
- Tests : 40 nouveaux. Suite complète : 214 réussis, 1 sauté.

### Constater la mise en service des listes allégées

Travaux du 23 décembre, de 09 h 34 à 10 h 00 UTC.

- La version `31717d6` est en service sur la VM depuis 09 h 43 UTC, après une sauvegarde aux empreintes vérifiées. `check_stack.sh` : PASS. Parcours Playwright sur le site en service : 15 contrôles réussis, sept fiches réelles.
- Charge T10 refaite sur le service réel : `/latest` tient la cible. Pour les prévisions, 50 lectures au même instant sans réponse prête prennent de 1,0 à 2,7 s : la cible de 1 s n'est pas tenue. En lecture continue, quatre séries sur cinq restent sous 0,3 s ; la première est montée à 3,3 s, cause non établie.

### Alléger les listes de prévisions et corriger les fiches réelles

Travaux du 23 décembre, de 07 h 14 à 07 h 45 UTC.

- Constat : sur le registre de trois jours, 50 lectures simultanées des prévisions prennent 4 à 9 s sur la VM. Chaque liste pèse 441 Ko et partait sans compression.
- L'API compresse une seule fois chaque réponse partagée, Caddy compresse le reste du site, et la page Anticiper ne demande que les 48 heures qu'elle montre. Essai sur la VM : 95 % des réponses sous 0,25 s en lecture continue, contre 2,6 s. Quand 50 lecteurs arrivent au même instant sans réponse prête, il faut encore 1,2 à 2,2 s : la cible de 1 s n'est pas atteinte dans ce cas.
- Fiches de preuve : le recalcul d'une fiche ne reste plus affiché sur la suivante. Une prévision invalide, manquante, en conflit ou une abstention le dit, au lieu d'annoncer un relevé à venir. La raison d'une abstention tient sur un écran de 320 px.
- Un onglet ouvert pendant une mise à jour du site se recharge seul au lieu de devenir vide. Un fichier disparu répond 404 et la page d'accueil n'est plus gardée en mémoire par le navigateur.
- La légende des graphiques compte les relevés publiés sans valeur, à ne pas lire comme zéro.
- `check_stack.sh` échoue si le site part sans compression. Le parcours Playwright ouvre une fiche réelle par état du registre et contrôle sept pages de 320 à 1 500 px.

### Reprendre une copie interrompue

Travaux du 23 décembre, jusqu'à 07 h 13 UTC.

- Premier lancement par la minuterie en échec : l'espace de stockage répond « 403 » et non « 412 » pour un fichier déjà présent, à cause de la règle de conservation. Une copie relancée ou interrompue ne pouvait donc pas finir.
- `offsite_copy.py` reconnaît cette réponse précise ; tout autre refus reste une erreur. Le serveur de test répond maintenant comme le vrai.

### Envoyer chaque nuit les sauvegardes hors de la VM

Travaux du 23 décembre, de 06 h 58 à 07 h 10 UTC.

- `fluxivance-copie.timer` envoie chaque nuit la dernière sauvegarde dans un espace de stockage privé et gratuit d'Oracle, poste éteint. Chaque capture part une seule fois. La VM n'a qu'un lien d'écriture : elle ne peut ni lire, ni effacer, ni remplacer.
- `fetch_backup --link` remonte un lot de reprise depuis cet espace, sans la VM. Vérifié : 7 128 prévisions et 11 808 évaluations, aux mêmes empreintes que la base en service.
- Le premier essai de reprise a échoué sur une réponse « 503 » passagère : les lectures sont maintenant réessayées comme les envois.
- `check_stack.sh` échoue si la dernière copie a plus de 26 heures.
- Tests : 5 nouveaux, contre un serveur local qui imite l'espace de stockage. Suite complète : 172 réussis, 1 sauté.

## 20 décembre 2026

### Copier les sauvegardes hors de la VM et les restaurer pour contrôle

Travaux du 20 décembre, de 12 h 30 à 13 h 54 UTC.

- Constat : les sauvegardes de nuit n'existaient que sur la VM, et `restore_compose.sh` ne savait pas les reprendre. Le registre des prévisions n'avait aucune autre copie.
- `python -m scripts.cloud.fetch_backup` : rapatrie la dernière sauvegarde sur le poste, compare les empreintes, restaure la base dans une base jetable, relit chaque capture et écrit un lot de reprise complet. 7 copies gardées.
- Première copie faite et restaurée : 1 842 captures, 216 prévisions et 60 évaluations, aux mêmes empreintes que la base en service.
- Guide de la VM : copie et reprise sur une VM neuve. Restent à faire : la copie automatique, poste éteint, et une reprise chronométrée sur une VM neuve.
- Recherche d'une VM Ampere à Montréal arrêtée à 12 h 53 UTC après 400 séries d'essais sans place : tâche Windows retirée, boucle arrêtée. La plateforme reste sur la VM Micro.
- Guide de la VM : la tâche Windows de la collecte du poste, en pause depuis le 11 décembre, ouvrait une fenêtre toutes les 15 minutes. Commandes pour la désactiver et la réactiver.
- Tests : 5 nouveaux contrôles de la copie ; ceux de `scripts/cloud` tournent désormais dans la CI.

### Mesurer la charge sur la VM après le partage des lectures

Travaux du 20 décembre, de 12 h 02 à 12 h 23 UTC.

- VM mise à jour vers `1975597`, sans passage de collecte manqué. Recette complète réussie à 12 h 22, après une première tentative interrompue par un lot en retard chez le fournisseur.
- Charge T10 refaite avec 50 lecteurs simultanés : au plus 617 ms au 95e centile pour le dernier relevé et 951 ms pour les prévisions quand tout est à recalculer, au plus 576 ms quand la réponse est déjà en mémoire. La cible de 1 s est atteinte, avec peu de marge pour les prévisions.
- Recette de l'observatoire, backlog et ADR 0003 à jour.

### Constater la mise en service des prévisions et partager les lectures de l'API

Travaux du 20 décembre, de 10 h 25 à 12 h 00 UTC.

- Prévisions en service sur la VM depuis 10 h 34 UTC : 84 premières prévisions réelles scellées au lot de 09 h 50, dont 27 de LightGBM en ombre, et 12 vérifiées à 11 h 23 par le relevé suivant. Déroulé et contrôles : `reports/observatoire/recette.md`. Premier bilan prospectif le 19 janvier 2027.
- Charge T10 mesurée pour la première fois sur la VM Micro, avec 50 lecteurs simultanés : environ 1 s au 95e centile pour le dernier relevé, 1,1 à 2,0 s pour les prévisions. La cible de 1 s n'est pas atteinte.
- API : les lectures publiques identiques sont partagées pendant 10 secondes (`apps/api/cache.py`, `FLUXIVANCE_CACHE_SECONDS`). Un seul calcul sert tous les lecteurs simultanés. Ni l'administration, ni l'assistant, ni les exports, ni l'état de santé n'y passent, et une erreur n'est jamais gardée. Sur le poste, le dernier relevé répond au moins deux fois plus vite ; l'effet sur la VM reste à mesurer.
- Interface : les périodes récentes sont arrondies à la minute, pour que deux lecteurs demandent la même adresse.
- Tests : lecteurs simultanés, expiration, erreur, lecteur qui abandonne, mémoire bornée, chemins exclus. Suite complète sur la base synthétique : 157 réussis, 1 sauté.

### Ouvrir la porte des prévisions et mettre LightGBM en ombre

Travaux du 20 décembre, de 8 h 00 à 10 h 24 UTC.

- G1 accepté ([ADR 0008](docs/decisions/0008-ouverture-g1.md)) : sur sept jours et par site, aucun passage manqué, un lot pour 165 heures sur 168, les nombres de patients pour 122. Les trous viennent du fournisseur ; aucun n'est comblé. `forecasting.enabled` passe à vrai dans le registre.
- Contrôle horaire de G1 : il montre désormais les heures avec une valeur pour chaque mesure, et plus seulement les heures avec un lot. La décision s'affiche à côté du résultat du calcul, sans le remplacer.
- LightGBM en ombre ([ADR 0009](docs/decisions/0009-modeles-en-ombre.md)) : ses prévisions sont scellées et vérifiées dans le même registre que les modèles simples, ses scores sont publiés, ses prévisions ne sont pas affichées. Il passe en dernier : une panne de sa part ne bloque ni les modèles simples ni la vérification. Un paquet remplacé entre deux relevés n'émet pas deux fois à la même origine.
- Paquets de modèles immuables (`ml.classical.train`, `ml.classical.bundle`) : empreinte de chaque fichier, versions des bibliothèques, commit du code. Fichier altéré, autre version de LightGBM, données synthétiques ou modèle appris après l'heure de coupure : refusés. L'apprentissage sur données réelles exige un code validé dans Git.
- Rejeu sur les relevés reçus du 13 au 20 décembre (`ml.evaluation.replay`) : LightGBM ne fait pas mieux que le dernier relevé connu à 1 et 3 heures, et réduit l'erreur de 10 % à 6 heures (6 % contre le meilleur modèle simple), avec des intervalles trop étroits. Rapport : `reports/backtest/rejeu_20261220`.
- Naïfs journalier et hebdomadaire en version 2 : seule l'heure de référence est exigée. La version 1 voulait 168 heures sans trou et n'aurait rien prévu de la semaine.
- Service de prévision `forecaster` dans Compose (profil `prevision`), dans une image à part avec LightGBM. La CI l'essaie sur x86 et ARM64 avec un modèle synthétique ; `check_stack.sh` vérifie que son dernier passage est récent et réussi.
- Vérification des échéances : une prévision déjà vérifiée n'est relue que si un relevé plus récent est arrivé. Sur deux jours de registre, un passage descend de 3 s à 0,1 s.
- Interface : état réel du registre sur Observer, LightGBM sur Moteur, mention « en ombre » sur Vérifier, motifs d'abstention en clair, tableaux de scores et de preuves en fiches sur téléphone, étiquettes d'horizon qui ne se chevauchent plus.
- Relecture indépendante avant publication. Corrigés à sa suite : double émission possible au changement de paquet, paquet synthétique accepté par le service, fichier altéré découvert au milieu d'un passage, prévisions en ombre lisibles avant leur échéance, porte vue ouverte par l'API sans le fichier de la décision, rejeu comparé au seul dernier relevé.
- Tests : paquets, refus, émission en ombre, panne isolée, révision tardive, filtrage de l'API, fichiers présents dans l'image. Suite complète sur la base synthétique : 151 réussis, 1 sauté (mesure de charge sur demande). Répétition du service sur une copie jetable de la base réelle, supprimée ensuite.

## 13 décembre 2026

### Ajouter LightGBM au comparatif G6 et le mettre à l'épreuve

Travaux du 13 décembre, de 1 h 10 à 2 h 15 UTC.

- Modèle d'apprentissage classique prévu par V6 : LightGBM 4.7.0 en régression quantile directe (q10, q50, q90 par horizon), sur l'écart à la dernière valeur, avec des variables connues à l'origine et le calendrier de Toronto. Apprentissage sur l'entraînement, arrêt anticipé et calibration conforme sur deux moitiés de la validation, réapprentissage avant le test. Code : `ml/classical`.
- Comparatif sur les mêmes archives et les mêmes couples que Chronos-2 et TimesFM 2.5 (champion, effectifs et MAE du champion identiques dans les 45 combinaisons) : LightGBM fait mieux que le meilleur modèle simple dans 37 cas, jeu égal dans 8, moins bien dans aucun. Sur toutes les origines de test : 35, 10 et 0. Intervalles à 80 % : couverture de 78 à 80 % selon l'horizon. Point faible : il sous-estime quand le niveau monte, notamment à Jonquière. Rapport : `reports/backtest/apprentissage_classique_20261212`.
- Relecture indépendante du modèle et du banc d'essai : aucune fuite, calcul déterministe, verdicts stables. Corrigés à sa suite : intervalles trop étroits, erreur de validation optimiste, arrêt du calcul quand un modèle appris s'abstient, purge plus courte que l'horizon acceptée sans erreur, prévision sur tous les fils du processeur.
- Banc d'essai : appariement horizon par horizon entre les méthodes qui peuvent y répondre (les contextes de 24 et 72 heures et les horizons au-delà de 24 heures ne donnaient aucun score), option `--complete-windows` pour retrouver les couples du comparatif neuronal, verdicts avec 2 000 tirages bootstrap (mêmes verdicts qu'avec 500 sur ce comparatif).
- Ressources : 8 à 15 s d'apprentissage par mesure sur le processeur du poste, moins de 100 Mo de mémoire, moins d'une milliseconde par prévision.
- Dépendances verrouillées dans `ml/classical/requirements.txt`, installées par la CI, qui lance aussi le backtest synthétique avec LightGBM. Séparateur «, » retiré des titres des rapports du comparatif neuronal.
- Tests : variables sans lecture du futur, calendrier, abstentions, purge, calibration, contextes courts et horizons longs, commande complète.

## 12 décembre 2026

### Comparer Chronos-2 et TimesFM 2.5 aux méthodes simples sur l'historique

Travaux du 12 décembre, de 21 h 50 à 22 h 45 UTC.

- Comparatif rétrospectif G6 sur les deux archives historiques qualifiées (Boussole et miroir GitHub), relues depuis les copies de l'audit aux empreintes vérifiées : 3 hôpitaux, 3 mesures, horizons de 1 à 24 heures, test du 9 novembre au 1er décembre. Résultats rangés comme reconstruits : ils ne valident aucune prévision prospective.
- Sur 45 combinaisons, TimesFM 2.5 bat le meilleur modèle simple dans 34 cas, fait jeu égal dans 10 et moins bien dans 1 ; Chronos-2 : 31, 12 et 2. Le champion simple est choisi sur la validation, jamais sur le test. L'occupation à 1 heure reste mieux servie par la dernière valeur. Rapport : `reports/backtest/retrospectif_20261212`.
- Banc d'essai : réunion de plusieurs archives heure par heure (1 490 heures en double par hôpital, aucun conflit), challengers calculés par lots sur les mêmes fenêtres que les baselines, comparaison au champion avec intervalle bootstrap, mesures de mémoire GPU et de temps.
- Adaptateurs : méthode `quantiles` par lots, partagée avec `forecast` ; choix du GPU pour Chronos-2 ; TimesFM 2.5 par lots de 32, soit 3 ms par fenêtre au lieu de 128 ms, sorties identiques à 0,000008 près.
- Environnement séparé, versions testées verrouillées dans `ml/deep/requirements.txt` (PyTorch 2.11.0 avec CUDA 12.8). Nouveau `scripts/fetch_checkpoints.py` : télécharge les poids aux révisions du manifeste et vérifie leurs empreintes.
- Tests : réunion des archives, prévisions par lots, abstentions de TimesFM au sein d'un lot, téléchargement épinglé et poids altérés. Suite complète sur la base synthétique : 121 réussis, 1 sauté (mesure de charge sur demande).
- Ajout du rapport JSON de la vérification du lot du 11 décembre (16 h 21 UTC, PASS), cité par la recette de la bascule sur la VM et resté hors du commit précédent.

## 11 décembre 2026

### Mettre en service le déclenchement externe de la collecte en ligne

Travaux du 11 décembre, de 17 h 50 à 19 h 00 UTC.

- Jeton à granularité fine `fluxivance-declencheur` créé : dépôt `gotflo/fluxivance` seul, Actions en lecture et écriture, échéance au 10 décembre 2027. Sa valeur n'apparaît nulle part dans le dépôt.
- Deux tâches cron-job.org créées : `collecte` aux minutes 4, 19, 34 et 49 de chaque heure, `controle` à la minute 52, en POST sur l'API de GitHub.
- Premiers lancements, tous réussis : `collecte` à 18 h 04, 18 h 19, 18 h 34 et 18 h 49 UTC, `controle` à 18 h 52 UTC avec l'intégrité de l'archive PASS. Du 9 au 11 décembre, le planificateur de GitHub n'avait lancé qu'un ou deux passages de `collecte` par jour.
- ADR 0007 acceptée et en service, avec une section « Mise en œuvre ». Guide de la collecte en ligne : date de mise en service, échéance du jeton, fuseau des tâches sans effet sur les minutes. README et ticket F02 à jour : collecteur sur la VM, poste en pause, déclenchement externe en place.

### Mettre la plateforme en service sur une VM Micro gratuite

Travaux du 11 décembre, de 16 h 00 à 16 h 45 UTC.

- Constat : la capacité Ampere manque toujours à Montréal (série 18 de la boucle à 15 h 59 UTC, refusée). La forme x86 `VM.Standard.E2.1.Micro`, elle aussi toujours gratuite, est prise sur un autre stock.
- `oracle_launch_retry.py --micro` : crée la VM Micro `fluxivance-micro` avec un verrou, un journal et un état distincts ; la boucle Ampere continue sans la voir. La taille ne se règle que sur une forme Flex.
- VM Micro créée au premier essai, puis plateforme déployée selon le guide : préparation, secrets, images, pause de la collecte du poste, lot vérifié, reprise, démarrage, import de la branche `archive`, recette et sauvegarde, toutes au vert. Détail dans la recette de l'observatoire.
- Le collecteur tourne désormais sur la VM, toutes les 15 minutes ; la collecte du poste est en pause.
- Guide de la VM : section « En attendant l'Ampere », commande d'export corrigée (`python -m scripts.check_archive_restore`, le lancement direct du fichier échouait à l'import du paquet `scripts`).
- Tests : valeurs par défaut de l'Ampere inchangées, rien de partagé entre les deux boucles, taille absente de la demande Micro.

### Reprendre la création de la VM Oracle après un redémarrage du poste

Travaux du 11 décembre, de 12 h 40 à 13 h 05 UTC.

- Constat : le poste a redémarré dans la nuit (6 h 32 UTC). PostgreSQL et le collecteur se sont arrêtés à 6 h 15 UTC et n'ont repris qu'à 10 h 37 UTC, relancés à la main. La tâche Windows de reprise visait un PowerShell disparu ; elle a été réparée avec `local_archive.ps1 install-startup` (PowerShell du système), essai manuel au code 0.
- Nouveau `scripts/cloud/oracle_launch_task.ps1` (`install`, `status`, `remove`) : tâche Windows `Fluxivance-VM-Oracle` qui relance la boucle de création à l'ouverture de session et toutes les 15 minutes, sans fenêtre et sans limite de durée.
- `oracle_launch_retry.py` : une seule boucle à la fois (verrou sous `data/local/`) ; plus rien à faire une fois la VM enregistrée ; sans console, les erreurs imprévues vont au journal.
- Borne de l'offre gratuite corrigée : 2 OCPU et 12 Go Ampere pour tout le compte depuis la réduction de 2026, au lieu de 4 OCPU et 24 Go. Les tailles demandées (2:12 puis 1:6) restaient dans la limite.
- Tests : seconde boucle refusée tant que la première tient le verrou, tailles au-delà de 2 OCPU ou 12 Go refusées.

### Relancer automatiquement la création de la VM Oracle

Travaux du 11 décembre, de 9 h 20 à 10 h 45 UTC.

- Constat : dans la région d'origine (Montréal, un seul domaine de disponibilité), la création de la VM Ampere échoue avec « Out of capacity for shape VM.Standard.A1.Flex », en 2 OCPU et 12 Go comme en 1 OCPU et 6 Go. Changer de région n'est pas possible pour une VM gratuite : la région d'origine est définitive et le compte ne peut pas en ajouter.
- Réseau `fluxivance-vcn` créé par l'assistant d'Oracle (sous-réseau public, passerelle Internet) : créé depuis le formulaire de l'instance, il ne permettait pas d'attribuer l'adresse IPv4 publique.
- Nouveau `scripts/cloud/oracle_launch_retry.py` : un essai de création toutes les 10 minutes environ, en alternant 2 OCPU et 12 Go puis 1 OCPU et 6 Go, uniquement dans l'offre gratuite ; jamais de doublon (vérification préalable d'une instance active du même nom) ; rythme triplé sur limitation de débit (429), reprise après une coupure réseau ou une panne passagère, arrêt sur toute autre erreur ; journal et adresse IP sous `data/local/`, non suivi. Le kit Oracle reste hors des dépendances du produit, dans un environnement séparé.
- Constat pendant la mise au point : deux créations à une minute d'écart reçoivent un 429, d'où un seul essai par série et aucune relance interne du SDK.
- Tests : tailles limitées à l'offre gratuite, alternance des tailles, tri des erreurs, choix de l'image complète plutôt que Minimal.
- Guide de la VM : création préalable du réseau, relance automatique (clé d'API, essai à blanc, lancement, suivi, arrêt).

## 7 décembre 2026

### Consigner la recette de la plateforme démarrée dans la CI

- Recette de l'observatoire : résultats de la première exécution du job `compose` qui démarre la plateforme, sur x86 et sur ARM64 (exécution 47963544615, commit `0656a1d`) : démarrage, sauvegarde relue, redémarrage, import de la branche et contrôle G1, tous PASS.

### Préparer la plateforme pour la VM gratuite Oracle et la démarrer dans la CI

Travaux du 8 décembre, de 1 h 19 à 1 h 31 UTC, après le choix du serveur Oracle.

- CI : le job `compose` démarre désormais la plateforme, sur x86 et sur ARM64 (l'architecture des VM Oracle A1) : base vide, migrations, rôles, API derrière le site, redémarrage sur la base existante, sauvegarde relue, import de la branche `archive` et contrôle G1 sur une archive synthétique vide. Le collecteur n'est jamais démarré : aucun appel aux sources.
- Nouveau `scripts/cloud/check_stack.sh` : recette de la plateforme en service, commune à la CI et à la VM.
- Nouveau `scripts/cloud/archive_sync.sh` : sur la VM, mise à jour d'une copie en lecture seule de la branche `archive`, import dans la base avec le rôle du collecteur, puis revue G1 écrite dans `data/local/controle/`.
- Conteneur applicatif : actions `import-archive` et `controle` (`infra/entrypoint.py`), scripts d'import et de contrôle copiés dans l'image.
- `scripts/online_control.py` : options `--code-version` et `--scope` ; le résumé de la VM se présente comme celui de la base en service.
- `provision_vm.sh` : minuterie horaire `fluxivance-archive.timer` ; les deux minuteries restent inactives tant que le projet Compose en service n'est pas inscrit dans `/etc/default/fluxivance`.
- Tests : modes de la VM et validation de leurs paramètres, migrations présentes dans le contexte de construction, révision visée par l'entrée Compose égale à la dernière migration.
- Guide de la VM réécrit (création du compte, clé SSH, bascule, suivi, mise à jour) ; ADR 0003 acceptée pour les points 1 à 3 avec le choix du serveur ; ADR 0007, README, backlog et guides annotés.

### Contrôler G1 en ligne et préparer un déclenchement fiable de la collecte

Travaux du 7 décembre, de 23 h 13 à 23 h 45 UTC.

- Constat : depuis l'activation, le planificateur de GitHub n'a lancé qu'un passage de collecte sur 52 créneaux ; le collecteur du poste échouait depuis 10 h 54 UTC (`ConnectError`) et a été relancé à 23 h 16 UTC ; la tâche Windows de reprise vise un exécutable disparu.
- Nouveau workflow `controle` : chaque heure, base PostgreSQL 16 jetable reconstruite à partir de la branche `archive`, import, revue G1 par `verify_archive`, puis publication de `controle/ETAT.md`, `controle/etat.json` et `controle/historique.jsonl` dans la branche.
- Nouveau module `scripts/online_control.py` et ses tests (`tests/test_online_control.py`).
- Guide de la collecte en ligne : déclenchement par l'API de GitHub depuis cron-job.org, avec un jeton limité aux Actions de ce dépôt, et lecture du contrôle en ligne.
- ADR 0007 au statut proposé : la branche `archive` devient l'archive de référence ; le jeton, le compte du service externe et l'hébergement du reste de la plateforme restent à décider.
- README, backlog et recette mis à jour.

### Passer les actions GitHub en version 7

- Workflows `ci` et `collecte` : `actions/checkout`, `actions/setup-python` et `actions/setup-node` passent de v4 et v5 à v7, écrites pour Node 24. Les exécutions affichaient un avertissement de dépréciation de Node 20.
- Notes de version relues de v5 à v7 : les changements incompatibles portent sur des réglages que le dépôt n'utilise pas (entrée `pip-install` retirée, identifiants Git écrits dans un fichier séparé, cache npm automatique). La collecte désactive déjà la conservation des identifiants, et le cache npm de la CI est déclaré explicitement.
- Guide de la collecte en ligne mis à jour.

### Activer la collecte en ligne et passer la base réelle à la migration 0005

Travaux du 7 décembre, de 10 h 15 à 10 h 40 UTC, après l'acceptation de l'ADR 0005.

- Collecte en ligne activée : variable de dépôt `COLLECTE_EN_LIGNE` à `actif`, premier passage réussi (HTTP 200, trois sites validés) et création de la branche `archive`.
- Base réelle sauvegardée, puis migrée de `0003_contrat_requis` à `0005_collecte_en_ligne` ; la capture en ligne y est importée sans doublon. Les tables de prévision restent vides.
- API : le registre de prévision n'est plus tenu pour ouvert du seul fait que ses tables existent. Il faut que la porte `forecasting` soit ouverte ou qu'une émission soit déjà inscrite. Message d'attente de G1 mis à jour. Nouveau test dans `tests/test_ledger_api.py`.
- Conteneurs : `infra/entrypoint.py` vise `0005_collecte_en_ligne`, pour accepter une base restaurée depuis le poste.
- Installation locale : `local_archive.ps1 setup` applique `0005_collecte_en_ligne` ; `provision_reader.py` accorde la lecture de `online_run`.
- ADR 0005 acceptée, avec la décision et sa mise en œuvre ; ADR 0001 annotée. Guide de la collecte en ligne, README, backlog et recette mis à jour, journal `reports/observatoire/collecte_en_ligne_20261207.txt` et rapport de contrôle de l'archive.

### Rendre le schéma d'architecture lisible et consigner la première CI

- README : le schéma Mermaid se lit maintenant de haut en bas. En disposition horizontale, ses treize blocs devenaient illisibles dans la largeur de la page du dépôt.
- Recette : résultat de la première intégration continue sur GitHub (tests Python, tests et compilation du site, construction des images Docker), toutes au vert.
- Ajout de cette entrée au journal.

### Documenter le projet : README, journal des modifications et backlog

- README réécrit : présentation, limites (ni triage, ni diagnostic, ni recommandation de lieu de soins), fonctionnalités par vue, architecture et modules, règles temporelles, pile technique et versions, jalons G1 à G7, démarrage local, collecte, tests et licence des données.
- Ajout de ce journal des modifications.
- Backlog V6 mis à jour au 7 décembre : nouvelle recette, ADR 0005 et 0006.

### Consigner la recette de l'observatoire et la dernière vérification de l'archive

Preuves produites du 4 au 7 décembre.

- `reports/observatoire/recette.md` : résultats du 7 décembre (tests Python, tests et compilation du site, 12 parcours navigateur) et état de l'archive réelle.
- Journaux bruts des tests, captures de l'accueil, du moteur, du mobile et de la fiche de preuve, mesures de charge locales et contrôles de restauration du 4 et du 5 décembre.
- Vérification de l'archive réelle du 7 décembre à 03 h 05 UTC : intégrité PASS, privilèges du collecteur PASS, G1 INCOMPLET après l'arrêt du poste du 5 au 7 décembre.

### Préparer une collecte en ligne, désactivée par défaut

Travaux du 7 décembre.

- Workflow GitHub Actions `collecte`, toutes les 15 minutes : lecture du flux public, archive gzip et manifeste JSONL écrits dans une branche orpheline `archive`.
- Interrupteur : le workflow ne s'exécute pas tant que la variable de dépôt `COLLECTE_EN_LIGNE` ne vaut pas `actif`.
- `services/collectors/online.py` : même contrat que le collecteur local (HTTPS, espacement d'au moins 5 minutes, `Retry-After`, suspension sur 401, 403, 410 et 451).
- Migration 0005 : journal `online_run` en ajout seulement.
- `scripts/import_online_archive.py` : réimport de la branche `archive` dans la base locale, avec recalcul des révisions.
- Vérificateur d'archive : les exécutions en ligne importées comptent dans la couverture de G1.
- Guide [`infra/COLLECTE_EN_LIGNE.md`](infra/COLLECTE_EN_LIGNE.md) et ADR 0005, au statut proposé : trois décisions restent à prendre.
- Tests : `tests/test_online_collect.py`, `tests/test_online_import.py`.

### Conteneuriser l'application et préparer un hébergement gratuit

Travaux du 4 au 6 décembre.

- `infra/compose.yaml` : PostgreSQL 16, initialisation des migrations, API, serveur web Caddy et planificateur de collecte dans des conteneurs séparés. Les secrets sont générés sur l'hôte, hors du dépôt (`infra/generate_secrets.py`).
- Images de l'application et du site, contexte de construction en liste blanche (`.dockerignore`).
- Variante d'exposition publique facultative (`compose.public.yaml`, `Caddyfile.public`).
- Guide de déploiement gratuit et paquet de migration (`scripts/cloud`) : sauvegarde vérifiée, restauration et reçu horodaté.
- CI GitHub Actions : tests Python sur un PostgreSQL 16 éphémère, tests et compilation du site, construction des images.
- ADR 0003, au statut proposé : le compte d'hébergement reste à créer.
- Test `tests/test_container_context.py` : l'image embarque chaque module importé par l'API et les workers.

### Construire l'observatoire web selon la revue « pli cacheté »

Travaux du 4 au 7 décembre.

- `apps/web` : React 19, TypeScript, Vite et ECharts. Vues Observer, Établissement, Comprendre, Anticiper, Vérifier, Moteur, Interroger et Administration.
- En-tête bleu nuit portant les quatre verbes, battement de collecte global (96 créneaux de 15 minutes), accueil en pistes ordonnées d'ouest en est, zone scellée des prévisions, trous hachurés et nommés.
- Fiche de preuve : chronologie, empreintes, sceau, recalcul local de l'erreur et impression. La démonstration synthétique est produite par `scripts/build_demo_proof.py`.
- Poppins pour le texte et Geist Mono pour les mesures et empreintes, servies localement. Thèmes clair et sombre, palette `Ctrl+K`, barre d'onglets sur mobile.
- Revue design (`docs/design/DESIGN_RESEARCH.md`), ADR 0004 (pistes plutôt que cartes) et ADR 0006 (typographie et retour à la revue).
- Parcours navigateur Playwright (`tests/browser/observatoire.py`).

### Ajouter l'agent à outils en lecture seule

Travaux du 4 au 6 décembre.

- `services/agent` : graphe LangGraph (garde-fou, plan, appels d'outils, réponse, contrôle de fidélité) et progression en SSE.
- Neuf outils en lecture seule sur l'archive, le registre et le contexte. Aucune requête SQL libre, aucun outil d'écriture, aucun accès web.
- Client pour Qwen3-4B-Instruct-2507 servi localement, avec repli déterministe en l'absence du modèle. Délais et nombre d'appels bornés.
- Refus des demandes de triage, de diagnostic ou de choix d'un lieu de soins. Abstention quand aucune pièce ne répond.
- Tests : scénarios T17 (`tests/test_agent_t17.py` et sa fixture), contexte et agent.

### Exposer l'archive, le contexte et le registre par une API en lecture seule

Travaux du 4 au 6 décembre.

- `apps/api` (FastAPI) : derniers relevés, historique paginé, couverture, export CSV sourcé, registre des prévisions, fiches de preuve, état du moteur (`/engine`) et administration protégée par jeton.
- Rôle PostgreSQL lecteur dédié (`scripts/provision_reader.py`), pool de connexions, transactions en lecture seule.
- `services/context` : calendrier America/Toronto (fériés, changements d'heure, saisons) et ses routes.
- `scripts/observatoire.ps1` : lancement local de l'API, qui sert aussi le site compilé.
- Tests : archive, registre, moteur ; mesure de charge T10, lancée sur demande.

### Ajouter le registre prospectif, les baselines et l'évaluation rolling-origin

Travaux du 4 au 6 décembre.

- Migration 0004 : registre des modèles, captures de features, prévisions, cibles observées et évaluations. Tables en ajout seulement, protégées par déclencheurs. Contrainte `origin_at <= cutoff_at <= generated_at < target_at`.
- `packages/features` : entrées connues au cutoff, rejet de toute valeur future.
- `ml/baselines` : persistance, naïf quotidien, naïf hebdomadaire.
- `ml/deep` : adaptateurs Chronos-2 et TimesFM 2.5, révisions et empreintes des poids épinglées. Aucun poids téléchargé.
- `ml/evaluation` : backtest rolling-origin et scores (MAE, RMSE, biais, effectifs).
- `services/forecasting` : émission soumise à la porte G1, fermée dans `config/sources.yaml` tant que G1 n'est pas décidé, et démonstration synthétique isolée.
- `services/validation` : rapprochement entre prévision et relevé (tolérance de dix minutes, délai de grâce, corrections tardives), évaluations en ajout seulement.
- ADR 0002 : corrections d'architecture.
- Tests : registre, backtest, contrats des adaptateurs.

### Fiabiliser la collecte locale pendant la recette G1

Travaux du 4 au 7 décembre.

- `scripts/local_archive.ps1` : verrou du lanceur, arrêt du planificateur seulement entre deux collectes (verrou consultatif PostgreSQL), commandes `pause-collection` et `resume-collection`. La tâche planifiée utilise le Windows PowerShell du système et se relance toutes les 15 minutes. La base de collecte reste à la migration 0003 pendant G1.
- `services/collectors/provision.py` : fichier de mot de passe configurable, droits en ajout seulement sur les tables du registre lorsqu'elles existent.
- `.gitattributes` (fins de ligne) et `.env.example` (variables, sans aucun secret).
- ADR 0001 : le développement continue pendant G1, sur la base synthétique uniquement.

## 3 décembre 2026

### Revalider les sources MSSS et fiabiliser la recette de l'archive S1

- Revue S1 du 3 décembre (`reports/data_audit/revue_s1_20261203`) : droits et licence CC BY 4.0 des données du MSSS, rapprochement entre le miroir patient.quebec et les fichiers du ministère, couverture et qualité cumulées.
- Migration 0003 : contrat de source obligatoire pour chaque nouvel instantané brut.
- Périmètre des premiers instantanés (`config/archive_legacy_scope.json`).
- Contrôle de restauration de l'archive (`scripts/check_archive_restore.py`) et comparaison avec le MSSS (`scripts/compare_msss.py`).
- Vérificateur d'archive renforcé, backlog V6 initial.
- Tests du vérificateur, de l'audit et du collecteur.

### Qualifier les ressources de Saguenay et lancer leur archivage hospitalier local

- Audit de l'environnement : Python, PostgreSQL, GPU et CUDA (`reports/data_audit/environnement.*`).
- Qualification des sources hospitalières, météo et routières pour les trois urgences du Saguenay, avec preuves HTTP, couverture et qualité. Registre des sources mis à jour.
- Schéma PostgreSQL initial avec Alembic (migrations 0001 et 0002) : archive brute, relevés révisés, journal de collecte, contrat de source.
- Collecteur hospitalier (`services/collectors`) : appel HTTPS toutes les 15 minutes, archive gzip avec SHA-256, révisions en ajout seulement, rôle PostgreSQL à droits minimaux.
- Lanceur local Windows (`scripts/local_archive.ps1`) et vérificateur d'archive (`scripts/verify_archive.py`).
- Tests du collecteur et du profil hospitalier.

### Importer la base de travail Fluxivance V6.0

- Cahier des charges V6.0, qui fait référence, et documents d'appui : architecture, sources de données, feuille de route, entraînement des modèles, spécification de l'agent, protocole de validation, critères de recette, identité de marque.
- Règles de contribution (`CONTRIBUTING.md`) et registre initial des sources (`config/sources.yaml`).
- Outil de diagnostic initial des sources (`scripts/audit_sources.py`) et son test.
- Logo (`assets/fluxivance-mark.svg`).
