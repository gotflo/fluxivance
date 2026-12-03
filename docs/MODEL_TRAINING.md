# Guide de mise en œuvre — Fluxivance V6.0

Créer un manifeste versionné par dataset, splits UTC disjoints avec purge des cibles traversant les frontières, paramètres et graines. Implémenter persistance et saisonniers avant Chronos-2 zéro-shot et TimesFM ; LoRA conditionnelle. Mesurer erreurs sur les mêmes cibles et enregistrer MLflow ; aucun modèle servi sans gate.

## Moteur de prévision

Deep Learning obligatoire à expérimenter ; modèle servi choisi par évaluation. Voir annexe B.

| Étape | Modèle et condition |
| --- | --- |
| Dès les premiers relevés | Persistance : dernière valeur connue. Mode expérimental, uniquement si source fraîche. |
| Après 7 jours valides | Naïfs quotidien et hebdomadaire ; historique exact disponible, sinon abstention ou persistance. |
| Dès corpus exploitable | ETS, LightGBM/XGBoost ; Chronos-2 zero-shot et TimesFM 2.5 en challengers. Comparaison à données identiques. |
| Après historique suffisant | Chronos-2 LoRA, GRU/TFT compact si utile ; champion par site/cible/horizon. Calibration sur validation séparée. |

### Entraînement et sorties

Prévoir 1/3/6 h, puis 12/24 h si qualifiées, depuis le dernier relevé MSSS ; conserver generated_at et lead_min. Ne jamais émettre une cible passée. Comptes non négatifs, taux non plafonné ; quantiles q10/q50/q90, intervalles et risque calibrés si effectif suffisant.

Seuils initiaux : zero-shot dès contexte suffisant ; fine-tuning après audit, cible ≥ 60 jours et ≥ 80 % couverture par série retenue. Séparer train, sélection, calibration et test. Ces seuils sont des conditions minimales d’expérimentation, non une garantie de qualité. Quatre saisons : couverture réelle, idéalement ≥ 12 mois.

### Évaluation rétrospective et ablations

Rolling-origin, test final verrouillé ; M0 naïfs, M1 hôpital, M2 calendrier, M3 multisite, M4 météo, M5 routes qualifiées. Retirer un bloc à la fois. Comparer baselines, ML, zero-shot et fine-tuning aux mêmes origines ; aucune causalité ni transfert patient déduit.

## Deep Learning : modèles retenus

Les modèles de fondation sont des réseaux neuronaux préentraînés ; aucun n’est déjà spécialisé sur nos urgences.

| Modèle | Rôle et justification |
| --- | --- |
| Chronos-2 (120 M) [R19] | Candidat principal, Apache 2.0 : Transformer séries temporelles, univarié/multivarié, covariables historiques et futures connues, quantiles. Zero-shot puis adaptation LoRA via Chronos2Pipeline.fit(). |
| TimesFM 2.5 (200 M) [R20] | Challenger Apache 2.0 ; prévision de séries et covariables via XReg. Comparer sur mêmes origines. Ne pas supposer supériorité. |
| GRU / TFT [R21] | Réseau compact PyTorch ; TFT multi-horizon interprétable, si corpus suffisant. Challenger local ou multisite. Complexité justifiée par résultats. |
| Moirai 2.0 [R22] | Licence CC BY-NC 4.0 : usage non commercial. Non retenu dans le socle réutilisable ; pas de dépendance. |
| Naïfs, ETS, LightGBM/XGBoost | Références indispensables : l’étude UC San Diego [R11] illustre l’intérêt de comparer familles statistiques, ML et fondation. |

### Pipeline d’apprentissage

1. Construire séries régulières UTC par site/cible, masquer les trous ; contexte 168 h initial si disponible, tester 24/72/168 h. 2. Zero-shot sur 1/3/6 h, 12/24 h expérimentaux. 3. Entraîner ML et DL sur mêmes fenêtres ; modèles globaux facultatifs avec identifiants/capacité et covariables qualifiées. 4. Fine-tuner Chronos-2 en LoRA (petit batch, early stopping, graines, checkpoint) uniquement sur train ; mesurer mémoire et durée. 5. Calibrer quantiles sur validation dédiée. 6. Tester sur périodes futures verrouillées et sur trois hôpitaux ; publier métriques et limites.

Les archives historiques peuvent accélérer l’expérimentation, mais ne valident pas quatre saisons. Le GPU local est un moyen de développement, pas une exigence de production ; inférence CPU ou GPU selon benchmark. Aucun fine-tuning lourd ni performance garantie.

## Sorties et qualification des modèles

Le réseau neuronal prédit ; le moteur de validation choisit le champion, même si c’est un modèle classique.

### Sortie canonique par site et horizon

Quantiles q10, q50, q90, estimateur point=q50, risque calibré de dépassement de 100 % si disponible, âge de données, source_revision_ids, modèle et revision du checkpoint, feature_snapshot, horizon nominal et lead réel, statut experimental/qualified/abstained. Les valeurs négatives de comptes sont corrigées selon une règle documentée avant évaluation ; taux non plafonné. Ne pas transformer automatiquement des quantiles clairsemés en probabilité précise.

### Évaluation et critères

Comparaison naïf persistance, saisonnier, ML, Chronos-2 zero-shot, TimesFM, Chronos-2 LoRA, GRU/TFT si éligible. MAE, RMSE, biais, MASE si dénominateur valide, pinball, couverture/largeur, Brier/PR-AUC pour événements si effectif suffisant. Rapport par site, cible, horizon et saison ; intervalles bootstrap par blocs si possible. Le critère cible de gain 10 % MAE sur attente +3 h est un objectif, pas une promesse. Le champion doit dépasser la meilleure baseline sur test temporel et confirmer en prospective ; sinon conserver baseline et DL en shadow.

### Tests et exploitation

T13 : téléchargement checkpoint, empreinte, licence, inférence reproductible sur fixture ; shapes/quantiles/non-négativité vérifiés. T14 : fine-tuning sans fuite, poids sauvegardés, réexécution, temps et VRAM mesurés. T15 : simulateur de panne worker, budget mémoire, repli modèle champion et registre préservé. T16 : comparaison zero-shot vs LoRA avec mêmes origines ; test verrouillé et rapport des résultats négatifs.

MLOps : enregistrer revision HF, hash des poids et données, Git commit, version dépendances, hyperparamètres et calibrateur dans MLflow ; promotion manuelle contrôlée, rollback. Recalculer les scores après révisions officielles sans modifier les prévisions. Surveiller dérive et fraîcheur ; réentraînement candidat seulement après données suffisantes.
