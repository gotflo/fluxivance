# Sécurité

## Signaler un problème

Merci de ne pas ouvrir de billet public. Dans l'onglet « Security » du dépôt, choisir « Report a vulnerability » : le message reste privé. Indiquer l'adresse ou le fichier concerné, les étapes pour reproduire le problème et ce qu'il permet de faire.

Merci aussi de ne pas essayer de saturer le site en ligne : il tourne sur une petite machine gratuite. La plateforme se lance en entier sur un poste avec Docker ([guide](infra/README.md)).

## Ce qui est couvert

Le code de la branche `main` et le site en service. Le site ne contient aucun dossier médical ni compte de visiteur, seulement des chiffres publics et agrégés.

## Ce qui protège le site

Le détail est dans la section [Sécurité](docs/ARCHITECTURE.md#6-sécurité) de l'architecture.
