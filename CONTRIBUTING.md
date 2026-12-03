# Fluxivance : règles de contribution
**Predictive Healthcare Intelligence**. L’intelligence qui anticipe les flux hospitaliers.
Devise : Observer · Comprendre · Anticiper · Vérifier.

## Autorité et méthode
- Lire `docs/CAHIER_DES_CHARGES.md` (V6.0, référence), puis `docs/DEVELOPMENT_ROADMAP.md` et le guide de la tâche. En cas de divergence, ne pas modifier silencieusement le périmètre : documenter l'ADR et demander décision si elle change un engagement, une dépense ou des droits.
- Inspecter les fichiers existants avant d'écrire ; préserver le travail de l'utilisateur. Travailler par jalons, avec modifications petites et testables. Ne pas annoncer qu'un test non exécuté a réussi.
- Toute source réelle doit passer par l'audit et la qualification. HTTP 200 n'est ni une licence ni un parseur valide. Ne contourner ni authentification, ni limitation, ni blocage ; ne pas désactiver TLS. Pas d'achat, d'inscription ou d'exposition publique sans autorisation.
- Utiliser exclusivement des données agrégées et licites. Aucun secret dans Git, logs ou exemples. Ne pas utiliser de dossiers médicaux, ne pas conseiller un lieu de soins ni produire de triage ou diagnostic. Pas d'affiliation institutionnelle implicite.
- Ne jamais combler des résultats manquants avec des chiffres fictifs. Les fixtures sont isolées et marquées synthetic ; interdites dans les tableaux de performance réelle. Si l'accès réseau est absent, documenter BLOCKED, ne pas feindre le téléchargement.

## Phase initiale obligatoire
1. Vérifier environnement, accès réseau autorisé, espace disque, Python, Docker, GPU et CUDA. Consigner sans exposer les secrets.
2. Exécuter `python -m unittest discover -s tests -v` puis `python scripts/audit_sources.py --config config/sources.yaml --out reports/data_audit` avec permissions réseau appropriées. Consulter les catalogues de la liste pour compléter les URL directes et les licences, sans scrapers non autorisés.
3. Produire `reports/data_audit/qualification.md`, `coverage.csv` et un registre mis à jour : statut, preuves de droits, colonnes, plage temporelle, couverture par site et cible, doublons, dates et qualité. L'outil livré ne fait qu'un diagnostic initial ; le compléter pour le schéma réel. Le statut `qualified` est une décision documentée, jamais automatique.
4. Démarrer l'archive hospitalière dès que l'API et les droits sont qualifiés. Si aucun flux hospitalier n'est exploitable, bloquer les prévisions réelles, signaler le problème, avancer seulement sur le code et les fixtures.

## Invariants techniques
- Python 3.12 (vérifier compatibilité des bibliothèques ML), PostgreSQL 16, Alembic, FastAPI, React/TS/Vite, workers séparés. Verrouiller les dépendances réellement testées. Ne pas imposer Kubernetes/Kafka ou une API payante.
- Tous les instants en UTC ; calendrier America/Toronto. `known_at <= cutoff_at <= generated_at < target_at` pour les prévisions. Les features historiques sont connues au cutoff ; aucune météo réalisée future, aucun remplissage de cible. Source/révision/hash conservés. Null distinct de 0. Taux d'occupation >100 % possible.
- `forecast` append-only, révisions d'observation et d'évaluation append-only. Les baselines, DL et ML doivent être évalués sur mêmes sites/cibles/origines. Jamais de réentraînement ou calibrage sur test verrouillé.
- Deep Learning obligatoire : Chronos-2 zéro-shot, TimesFM challenger, LoRA Chronos-2 si corpus suffisant ; PyTorch/MLflow. Mesurer VRAM/RAM et latence ; ne pas promettre de gain. Champion choisi par critères mesurés, DL en shadow si inférieur.
- Agent obligatoire : Qwen3-4B-Instruct-2507 + LangGraph + outils lecture seule et SSE ; calculs déterministes, preuves/horodatages, aucune SQL libre, aucun outil d'écriture, pas d'accès web arbitraire. Refuser triage/diagnostic, s'abstenir si preuve absente. Limiter appels, délais, concurrence. Repli déterministe.
- Tests reproductibles (pytest pour le produit, Playwright pour web), migrations, logs structurés, sauvegarde/restauration, CI. Ne jamais déployer une version non testée.

## À chaque fin de tâche
Donner : modifications, commandes exactes exécutées, tests PASS/FAIL/BLOCKED/NON EXÉCUTÉ, données/preuves et chemins, limites, décisions ADR, tâches suivantes et jalon. Aucun chiffre d'impact non mesuré ; ne pas faire de publication LinkedIn avant la livraison et les résultats réels. Le budget CPU et le calendrier sont des estimations, aucune dépense automatique.
