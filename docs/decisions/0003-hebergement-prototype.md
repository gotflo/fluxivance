# ADR 0003 : Hébergement gratuit du prototype et de la collecte

Proposition du 6 décembre 2026 : un hébergement gratuit pour le premier prototype et une collecte en continu. **Statut : acceptée le 7 décembre 2026 pour les points 1 à 3.** Le point 4 (exposition publique) a été accepté et appliqué le 30 décembre 2026. La création du compte, la carte de vérification et la VM se font à la main.

## Contexte

L'archive réelle tourne sur le poste Windows. Le 5 décembre à 06 h 17 UTC, la collecte s'est arrêtée : la tâche planifiée lançait un `pwsh.exe` embarqué par un outil tiers, disparu lors d'une mise à jour. Elle a repris le 7 décembre à 01 h 54 UTC. La veille du poste crée aussi des trous. G1 exige une couverture continue. Le cahier des charges (§ budget) prévoit un VPS de 15 à 35 $/mois ; l'utilisateur demande une option gratuite pour le prototype.

Besoin minimal : un processus permanent (collecte toutes les 15 min), PostgreSQL 16 persistant, l'API et le site. L'archive brute compressée pèse environ 1,2 Mo pour 4 jours : le stockage n'est pas une contrainte.

## Options examinées (vérifiées le 6 décembre 2026)

| Offre | Processus permanent | PostgreSQL persistant | Coût réel | Verdict |
| --- | --- | --- | --- | --- |
| Oracle Cloud Always Free | Oui : VM A1 ARM 2 OCPU / 12 Go au total (réduit en 2026), ou 2 x E2.1.Micro 1 Go | Oui, sur la VM (200 Go de bloc) | 0 $ dans la région d'origine ; carte demandée à l'inscription | **Retenue** |
| Google Cloud e2-micro | Oui, 1 Go de RAM, régions US seulement | Oui, 30 Go de disque standard | IPv4 externe facturée selon des sources tierces | Écartée : pas réellement gratuite |
| Render (gratuit) | Non : mise en veille après 15 min | Base gratuite supprimée après 30 jours | 0 $ | Écartée |
| Koyeb, Neon, Supabase | Mise à l'échelle à zéro ou quotas de calcul mensuels | Neon/Supabase : oui (0,5 à 1 Go), mais calcul plafonné ou pause après inactivité | 0 $ | Écartées pour le collecteur |

Sources : [Oracle, ressources Always Free](https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm), [InfoQ, réduction des quotas A1 (juillet 2026)](https://www.infoq.com/news/2026/07/oracle-cloud-free-tier-limits/), [Free tier GCP 2026 (source tierce)](https://dev.to/controlcloud/gcps-free-vm-still-bills-usd-365-a-month-of-ipv4-usd-300-of-balanced-disk-and-the-wrong-region-iod), [Comparatif des offres gratuites 2026 (source tierce)](https://dev.to/octave_nkurunziza_afb0512/free-tier-hosting-for-side-projects-in-2026-real-limits-6ab). Les chiffres des sources tierces sont à reconfirmer sur les pages des fournisseurs.

## Décision proposée

1. **Héberger le socle sur une VM Oracle Always Free**, région d'origine canadienne si disponible, Ubuntu 24.04, avec le modèle Compose existant. Les quatre images épinglées sont publiées en ARM64 et AMD64.
2. **Basculer le collecteur après une restauration vérifiée**, selon l'ADR 0001 : pause du poste, lot signé, reçu, `restore_compose.sh`, contrôle du dernier journal, puis profil `collecte`. Un seul producteur à la fois.
3. **Fiabiliser le poste en attendant** : `local_archive.ps1 install-startup` installe ou répare la tâche avec Windows PowerShell (livré avec le système) et ajoute une relance de `start` toutes les 15 minutes ; `start` est idempotent et respecte la pause. La réinscription de la tâche reste à lancer par l'utilisateur (configuration persistante du poste).
4. **Exposition publique facultative et séparée** : surcouche `infra/compose.public.yaml` (HTTPS automatique via Caddy, nom `sslip.io` sans inscription, administration jamais publiée, pas d'indexation). À activer seulement sur accord explicite.

## Conséquences et risques

- Oracle peut récupérer une VM gratuite jugée inactive sur 7 jours ; la collecte est légère, le risque est réel. Atténuation : sauvegarde quotidienne, copie hors VM chaque nuit (`scripts/cloud/offsite_copy.py`) et à la demande sur le poste (`scripts/cloud/fetch_backup.py`), procédure de reprise documentée. Le passage en paiement à l'usage serait une dépense : décision de l'utilisateur.
- La réduction des quotas A1 en 2026 montre que l'offre peut encore changer. Le modèle Compose reste portable vers un VPS payant (§ budget du cahier).
- La recette T10 (50 lecteurs, p95 < 1 s) est mesurée sur la VM Micro : cible atteinte le 20 décembre après le partage des lectures, manquée le 23 pour les prévisions sur un registre plus gros. Avec la compression, en service depuis le 23 décembre, une lecture continue tient la cible dans quatre séries sur cinq ; 50 lecteurs au même instant, sans réponse prête, la dépassent encore ([recette](../../reports/observatoire/recette.md)). Après un redémarrage forcé, tout revient seul en 119 s (23 décembre, VM identique).
- Le 23 décembre, reprise complète sur une seconde VM Micro, supprimée ensuite : 30 min 32 s, registre identique, pannes provoquées sans perte. Une seconde correction y tient la cible T10 quand l'adresse a été lue dans la minute ; une adresse jamais lue demande de 0,7 à 1,3 s ([recette](../../reports/observatoire/recette.md)).
- Le 29 décembre, avec des listes de prévisions allégées, la cible T10 est tenue dans 11 séries sur 12, adresses jamais lues comprises ([recette](../../reports/observatoire/recette.md)).

## Décision (7 décembre 2026)

Après la mesure du planificateur de GitHub ([ADR 0007](0007-exploitation-sans-poste.md)), le serveur Oracle a été retenu plutôt qu'un observatoire statique public sur GitHub Pages, pour faire tourner toute la plateforme sans le poste. Il crée le compte et la VM ; le déploiement se fait ensuite depuis le poste, par SSH, selon le [guide](../../infra/DEPLOIEMENT_GRATUIT.md).

Mise en œuvre préparée le 8 décembre 2026 (UTC) :

- la VM importe chaque heure la branche `archive` et écrit la revue G1 de sa base (`scripts/cloud/archive_sync.sh`, minuterie `fluxivance-archive.timer`) ; la collecte GitHub devient la copie publique indépendante de la collecte de la VM ;
- les minuteries de la VM restent inactives tant que le nom du projet Compose en service n'est pas inscrit dans `/etc/default/fluxivance` ;
- la CI démarre la plateforme sur x86 et sur ARM64, l'architecture des VM A1, et lui applique la recette `scripts/cloud/check_stack.sh`.

L'exposition publique (point 4) n'était pas incluse dans ce choix : elle a été décidée à part, le 30 décembre 2026, avec l'adresse gratuite `sslip.io`. Le même jour, avant l'ouverture, le profil public a été essayé sans rien ouvrir : il laissait passer l'administration, ce qui est corrigé et contrôlé par la CI.

[Guide de déploiement](../../infra/DEPLOIEMENT_GRATUIT.md), [ADR 0001](0001-developpement-pendant-g1.md)
