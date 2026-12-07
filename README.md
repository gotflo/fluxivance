# Archive en ligne Fluxivance

Branche orpheline alimentée par le workflow `collecte` de la branche principale, toutes les 15 minutes.
Elle contient uniquement des indicateurs publics agrégés par installation, sans donnée personnelle.

## Source et licence

Source : MSSS, Données Québec (CC BY 4.0). Agrégation et géolocalisation : Temps aux Urgences, https://patient.quebec. Transformations : Fluxivance.

Licence des données : CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).
Les fichiers sous `raw/` sont les réponses reçues, compressées en gzip sans autre modification.
Ce dépôt n'est affilié ni au MSSS ni à Temps aux Urgences, qui ne l'approuvent pas.

## Contenu

- `raw/<source>/<xx>/<sha256>.json.gz` : réponse valide, nommée par le SHA-256 du contenu décompressé.
- `raw/<source>/quarantine/<xx>/<sha256>.json.gz` : réponse refusée par la validation du schéma.
- `contracts/<sha256>.json` : entrée du registre des sources et périmètre utilisés pour la capture.
- `manifest/AAAA/MM/JJ.jsonl` : une ligne par exécution et par ressource, en ajout seulement.
- `state/<source>.json` : dernier appel, suspension et prochaine tentative permise.

Format et import local : `infra/COLLECTE_EN_LIGNE.md` sur la branche principale.

## Contrôle en ligne

Le workflow `controle` reconstruit une base jetable à partir de cette branche et vérifie la couverture de G1. Résumé : `controle/ETAT.md`. Rapport complet : `controle/etat.json`. Historique, une ligne par contrôle : `controle/historique.jsonl`.
