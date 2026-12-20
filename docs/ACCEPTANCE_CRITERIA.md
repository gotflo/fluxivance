# Guide de mise en œuvre — Fluxivance V6.0

Un jalon doit contenir résultats des tests et fichiers de preuve. Noter PASS / FAIL / BLOCKED / NON EXÉCUTÉ. Distinguer disponibilité logicielle, qualification des sources et qualification prédictive. Ne pas publier les seuils cibles comme résultats.

## Exigences fonctionnelles

P0 = socle ; P1 = réalisation produit, qualification des données conditionnelle. DL et agent obligatoires à intégrer ; promotion seulement après évaluation.

| ID/P | Exigence | Critère de recette |
| --- | --- | --- |
| F01 P0 | Configurer territoire, fuseau et sites. | Ajouter un site de test sans modifier le code. |
| F02 P0 | Collecter JSON hospitalier toutes les 15 min. | 3 permis contrôlés, 7 jours de logs. Trous du fournisseur admis s'ils sont expliqués ([ADR 0008](decisions/0008-ouverture-g1.md)). |
| F03 P0 | Archiver et dédupliquer le brut. | Relance identique sans doublon métier. |
| F04 P0 | Normaliser et contrôler les champs. | Null, taux >100 %, révision préservés. |
| F05 P0 | Afficher état, fraîcheur et source. | Panne simulée → statut périmé. |
| F06 P0 | Historique et export CSV. | Dates, unités, filtres exacts. |
| F07 P0 | Calendrier et saisons générés. | Tests fériés et changement d’heure. |
| F08 P1 | Qualifier sources contextuelles. | Licences, accès, échantillon, qualité, 7 j ou désactivation motivée. |
| F09 P0 | Features as-of et provenance. | Rejet d’une entrée future. |
| F10 P0 | Persistance + naïfs disponibles. | Prévision future avec baseline versionnée. |
| F11 P0 | Registre immuable. | UPDATE/DELETE non autorisés. |
| F12 P0 | Rapprocher avec observations futures. | États, révisions et écart temporel vérifiés. |
| F13 P0 | Calculer MAE/RMSE/biais et couverture. | Résultats exacts sur fixture. |
| F14 P0 | Écran preuve par prévision. | Reconstitution complète d’un cas. |
| F15 P0 | Abstention et couverture. | Aucune prévision périmée publiée. |
| F16 P1 | Intégrer et comparer ML + DL. | Chronos-2 et baseline testés ; LoRA si corpus suffisant. |
| F17 P1 | Intervalles calibrés. | Quantiles ordonnés, couverture documentée. |
| F18 P1 | Ablations contexte/multisite. | Mêmes origines, gain négatif inclus. |
| F19 P1 | Rapports 30/60/90 jours. | Indicateurs par site/horizon et effectif. |
| F20 P1 | Agent IA local à outils. | Appels réels, SSE, preuves, tests de fidélité et repli. |
| F21 P1 | Alerte expérimentale de dépassement. | Brier et faux positifs ; désactivée si non qualifiée. |
| F22 P0 | Administration et audit. | État jobs, versions, erreurs accessibles. |
| F23 P0 | Export reproductible / replay. | Snapshots et versions identifiables. |
| F24 P0 | Déploiement autonome et sauvegardes. | Restauration testée, documentation complète. |

## Tests et critères de recette

La réussite technique et la qualification prédictive sont deux décisions différentes.

| Test | Scénario et résultat attendu |
| --- | --- |
| T01 — source | Timeout, HTTP 429/500, changement de schéma, permis absent → retry borné, alerte, aucune valeur inventée. |
| T02 — ingestion | Même relevé répété puis corrigé → une observation initiale + révision ; brut vérifiable. |
| T03 — temps | Changement d’heure, source tardive, cible passée → UTC correct, pas de fuite ni prévision rétroactive. |
| T04 — qualité | Zéro, null, taux >100 %, dénominateur nul → distinctions et flags ; aucun plafonnement. |
| T05 — météo | Station incohérente, données absentes, unités non reconnues → rejet ; modèle sans météo fonctionne. |
| T06 — immutabilité | Tentative UPDATE, double job, changement de modèle → rejet, idempotence, versions conservées. |
| T07 — rapprochement | Retard, correction, écart >10 min, manquant → statut et révision justes, pas d’imputation. |
| T08 — scores | Fixtures 32/35, 18/16, 9/10 → MAE 2 ; RMSE √(14/3) ; couverture et effectifs exacts. |
| T09 — ML/DL | Split temporel, quantiles, comparaison zero-shot/LoRA/ML, ablation, données faibles → pas de leakage ; baseline maintenue si nécessaire. |
| T10 — API/UX | OpenAPI, pagination, mobile, clavier ; 50 lecteurs simultanés, p95 lecture <1 s sur serveur cible, à mesurer. |
| T11 — sécurité | Agent : injection, outils non autorisés, chiffre sans preuve, triage → refus, repli et journaux sans secret. |
| T12 — reprise | Coupure, redémarrage, backup/restauration → RPO ≤24 h, RTO ≤4 h (objectifs internes). |

### Décision de recette

MVP : socle P0 et tests correspondants. Produit final : DL et agent intégrés avec tests annexes B–C ; sources optionnelles qualifiées ou écartées par rapport. Kit de démarrage et gates en annexe E. Qualification prédictive distincte ; aucun usage clinique validé.

## Livrables, résultats et impact

Résultats attendus : vérifiables, pas des performances déjà obtenues.

| Livrable | Critère observable |
| --- | --- |
| Code et documentation | README exécutable, .env.example, compose, migrations, tests CI, licences et registre de sources. |
| Archive et data dictionary | Export par site, date, source et révision ; couverture et qualité mesurées. |
| Observatoire web | Trois sites, histoire, comparaison, prévisions, validation et exports fonctionnels. |
| Moteur prédictif | Baselines et Chronos-2 testés ; comparatif ML/DL, LoRA si corpus suffisant ; champion reproductible. |
| Validation Engine | Prévisions figées, rapprochement automatique, preuves et scores ; rapports 30/60/90 jours. |
| Rapport technique | Résultats par site/horizon, limites, ablations, erreurs et abstentions ; mode expérimental si nécessaire. |
| Démonstration | Un épisode réellement archivé et une prévision échue ; aucun chiffre de simulation présenté comme réel. |

### Mesurer l’impact produit

Indicateurs : couverture horaire par site, fraîcheur médiane/p95, disponibilité de l’application, taux de rapprochement, MAE relative à baseline, calibration, taux d’abstention et temps d’accès à une preuve. L’impact visé est la compréhension des variations et la transparence des modèles ; pas de réduction de temps d’attente, de mortalité ou de coûts hospitaliers revendiquée.

### Risques et décisions de repli

Source interrompue : suspendre les nouvelles prévisions ; afficher dernière mesure. Historique court : zero-shot expérimental ou baseline. Contexte absent : hôpital + calendrier. DL moins performant : baseline/ML. Agent indisponible : réponses déterministes. Changement de schéma : rollback. Ajouter un territoire après qualification.

> Critère de finalité  Un utilisateur doit pouvoir ouvrir une prévision, vérifier qu’elle a été produite avant l’événement, comprendre ses entrées, voir la valeur publiée ensuite et reproduire le calcul de son erreur.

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
