# Guide de mise en œuvre — Fluxivance V6.0

Émettre avant échéance, enregistrer les versions et la baseline au même cutoff, rapprocher sans imputer. Rapports 30/60/90 jours par site/cible/horizon/version avec effectifs, exclusions, erreurs, incertitude et couverture.

## Validation prospective

Le cœur du produit : prouver ce que l’on a prédit avant que l’événement se produise.

| Étape | Règle de preuve |
| --- | --- |
| 01 — Émission | Créer forecast_id, origin_at, generated_at, target_at, modèle, snapshot de features, baseline et empreinte ; transaction append-only. |
| 02 — Attente | Aucun changement des prévisions ; une nouvelle version est une nouvelle émission. Cible future uniquement. |
| 03 — Observation | À réception du relevé MSSS via l’API, rechercher la cible du même site et métrique. Ancrage horaire conservant minutes source ; tolérance ≤ 10 min, écart tracé. Jamais de réutilisation d’une observation pour deux heures cibles différentes. |
| 04 — Rapprochement | pending → verified ; missing/invalid/conflict après 24 h de grâce ; conserver les révisions tardives comme nouvelles évaluations, sans écrasement. |
| 05 — Évaluation | Calculer erreur signée, absolue, carrée, couverture intervalle et risque ; comparer sur mêmes cibles que baseline ; publier effectif et couverture. |
| 06 — Amélioration | Versionner modèle candidat ; promotion contrôlée par tests et rapport, rollback possible. |

La règle de jugement des bilans à 30, 60 et 90 jours est fixée par l'[ADR 0011](decisions/0011-regle-des-bilans.md).

### Indicateurs de recette et de fiabilité

MAE (patients ou points de pourcentage), RMSE, biais moyen, couverture/largeur intervalle ; risque de dépassement de 100 % uniquement si probabilités calibrées et classes observées (Brier, PR-AUC, faux positifs). Taux de prévisions rapprochées = vérifiées / éligibles arrivées à échéance. Publier aussi abstentions, données périmées et manquantes.

Objectifs internes : ≥ 95 % des prévisions éligibles rapprochées sur 30 jours et gain MAE cible de 10 % contre la meilleure baseline sur attente +3 h ; comparer les sites séparément, signaler incertitude (bootstrap par blocs si suffisant) ; pas de promotion si gain non démontré. Calibration 80 % : tolérance proposée 70–90 % avec effectif et largeur raisonnables, à verrouiller avant le test.

> Validation terrain accessible  La vérité de référence est le relevé agrégé MSSS publié ultérieurement, via le même miroir ; ce n’est pas une mesure indépendante au chevet. Aucun contact avec les hôpitaux requis. Après 90 jours : 58 320 valeurs théoriques pour 3 sites × 3 cibles × 3 horizons × 24 × 90 ; non indépendantes et non garanties.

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
