# Guide de mise en œuvre — Fluxivance V6.0

Démarrer la collecte dès S1 qualifiée ; ouvrir un ticket par exigence F01–F24. Pour chaque ticket : dépendances, tests T01–T18 concernés, preuves attendues et statut. Ne pas confondre les 16 semaines de développement et la durée de validation.

## Chronologie de développement

Estimation de charge pour une personne expérimentée ; collecte et validation en parallèle.

| Sprint | Travaux à exécuter dans l’ordre | Livrable / dépendance |
| --- | --- | --- |
| S1 • J1–7 | Lire CONTRIBUTING.md ; repo, Docker, DB ; audit des sources, licences et archives ; lancer collecte J1 après contrôle du JSON. | G1 : 7 jours de couverture ; si API indisponible, corriger avant toute prévision. |
| S2 • J8–14 | Normalisation, calendrier, interface, météo/routes si qualifiées ; import historique contrôlé. | G2 : trois sites et historique ; météo activée seulement si recette. |
| S3 • J15–21 | Features, persistance/naïfs ; forecast append-only, job de validation, états et fixtures. | G3 : début du registre prospectif. |
| S4 • J22–35 | Dashboard validation, preuve, exports, tests UTC, relecture, sauvegarde et reprise. | G4 : MVP fonctionnel expérimental. |
| S5 • J36–49 | Agent Qwen, outils, LangGraph, SSE ; sécurité, monitoring et rapports. | G5 : démonstration ; bilan G3+30 si échéance atteinte. |
| S6 • J50–70 | Chronos-2 zero-shot, TimesFM, ML ; corpus, splits, calibration ; LoRA si éligible. | G6 : rapport DL/ML vs baseline ; champion ou repli. |
| S7 • J71–112 | LoRA/TFT si éligibles, ablations, recette agent, robustesse, déploiement et documentation. | G7 : livraison technique 16 semaines ; qualification séparée. |
| G3 + 30/60/90 j | Bilans prospectifs distincts ; comparer baseline et challenger à partir de son émission. | Qualification par site/cible/horizon ; poursuivre archive. |
| Après ~12 mois | Analyser quatre saisons réellement couvertes, si effectifs suffisants. | Bilan annuel ; aucune promesse de gain saisonnier préalable. |

Charge estimée : 320–480 h (20–30 h/semaine sur 16 semaines), hors attente de données. DL et agent intégrés et testés ; seule la promotion du modèle dépend des résultats. Collecte et validation prospectives en continu.

## Contrôle des jalons et livraison

Gates de produit : ne jamais confondre une intégration technique avec une performance validée.

### G1 — Données

Rapport réseau + droits + schéma + couverture, registre d’activation et collecte 7 jours. Un échec de source facultative n’empêche pas le socle ; une absence totale de données hospitalières bloque les prévisions réelles.

### G2–G4 — Socle et Verify

Trois sites, UTC, données datées, baselines, registre append-only, preuve, rapprochement, historique et exports. Tests T01–T08 et T10/T12 applicables. Le MVP reste expérimental.

### G5 — Agent

Outils lecture seule, réponses sourcées, SSE, refus clinique, tests adversariaux, concurrence et repli. Rapport de fidélité et latence sur le matériel cible.

### G6 — Neural

Chronos-2 zero-shot et TimesFM comparés aux baselines/ML. LoRA si corpus admissible ; jeux temporels verrouillés et métriques par site/horizon. Si aucun gain, garder le champion classique et le DL en mode shadow.

### G7 — Livraison technique

Build reproductible, migrations, tests CI, sauvegarde/restauration, sécurité, guide opérateur, démo réelle si données disponibles. Qualification prospective distincte à 30/60/90 jours ; couverture annuelle pour les saisons.

Définition de terminé : un jalon est accepté uniquement avec les artefacts, tests et limites consignés. Indiquer PASS / FAIL / BLOCKED / NON EXÉCUTÉ. Aucun seuil de performance n’est considéré atteint sans résultat mesuré. Le cahier des charges peut évoluer par ADR, sans effacer l’historique.
