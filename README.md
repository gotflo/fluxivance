# Fluxivance
**Predictive Healthcare Intelligence**
*L’intelligence qui anticipe les flux hospitaliers.*

Observer · Comprendre · Anticiper · Vérifier.

Le collecteur S1 archive les relevés publics des urgences de Chicoutimi, Jonquière et La Baie. Le [rapport d’audit](reports/data_audit/qualification.md) présente les sources qualifiées, la couverture et les essais. Les mesures proviennent du MSSS via [Temps aux Urgences](https://patient.quebec/donnees). Les droits et attributions figurent dans le [registre](config/sources.yaml).

## Archive locale

Dans PowerShell 7, depuis la racine du projet, ces commandes affichent les derniers passages et vérifient les observations par relecture des fichiers compressés.

```powershell
.\scripts\local_archive.ps1 status
.\.venv\Scripts\python.exe -B -X utf8 -m scripts.verify_archive --out reports/data_audit
```

Pour la recette G1, ajouter `--require-review-ready`. Le code de sortie 3 signale une fenêtre incomplète ou à examiner, le code 1 un défaut d’intégrité et le code 2 un contrôle bloqué. Pour tester une restauration dans une base temporaire locale, exécuter `.\.venv\Scripts\python.exe -B -X utf8 -m scripts.check_archive_restore --out reports/data_audit`. Le dump et les copies de gzip sont conservés sous `data/local/restore_checks/`. [Revue de S1](reports/data_audit/revue_s1_20261203/revue.md)

Le planificateur utilise le Python 3.12 du projet et PostgreSQL 16 sur `127.0.0.1:55432`. Il programme une lecture toutes les quinze minutes. Les révisions et les réceptions de lots sont conservées séparément. Les fichiers gzip se trouvent sous `data/archive/patient_quebec/`, la base et les journaux sous `data/local/`. Ces chemins sont exclus de Git.

- `.\scripts\local_archive.ps1 start` relance la base et le planificateur. `restart` recharge le code du planificateur.
- `.\scripts\local_archive.ps1 once` exécute un passage en respectant la prochaine échéance autorisée.
- `.\scripts\local_archive.ps1 stop` arrête le collecteur et le serveur PostgreSQL de ce projet. La tâche Windows `Fluxivance-Collecte-Saguenay` prévoit leur reprise à l’ouverture de session. Pour maintenir un arrêt aux prochaines ouvertures, utiliser `Disable-ScheduledTask -TaskName Fluxivance-Collecte-Saguenay`.

Une machine éteinte ou en veille ne reçoit aucun relevé. Après une réponse HTTP 401, 403, 410 ou 451, le worker suspend les appels. Réexaminer les conditions d’accès avant toute réactivation. [Installation locale et journal des commandes](reports/data_audit/commandes.md)

## Procédure du kit de référence V6.0
1. Extraire le dossier ZIP, ouvrir sa racine dans VS Code. Vérifier Python 3.12 ou une version compatible. Si besoin initialiser un dépôt Git local (`git init`). Lire `CONTRIBUTING.md` et `docs/CAHIER_DES_CHARGES.md`.
2. Exécuter les tests locaux du script :
   ```powershell
   python -m unittest discover -s tests -v
   ```
3. Autoriser les requêtes HTTPS nécessaires dans l'environnement de travail, sans désactiver les protections globales. Exécuter le diagnostic initial :
   ```powershell
   python scripts/audit_sources.py --config config/sources.yaml --out reports/data_audit
   ```
   Le script utilise uniquement la bibliothèque standard Python. Il teste les URL directes répertoriées, limite chaque téléchargement, refuse les réponses HTML à la place de données et journalise SHA-256 et colonnes. Les catalogues restent des missions de découverte manuelle/assistée. Une sortie non nulle indique un échec de contrôle sur une source directe, pas nécessairement un échec de tout le projet.
4. Exécuter la mission initiale de l’annexe E du cahier des charges ; lire le rapport d’audit, décider de l'activation des sources, puis avancer suivant la roadmap. Les ressources sous licence compatible peuvent être intégrées ; obtenir accord avant tout achat.

## Contenu
- `CONTRIBUTING.md` : règles permanentes de travail, à la racine.
- `docs/CAHIER_DES_CHARGES.md` : transcription complète de la V6 (référence).
- Guides spécialisés : architecture, sources, roadmap, entraînement, agent, validation, recette, identité.
- `config/sources.yaml` : registre compatible JSON, décisions d’activation et périmètres d’utilisation.
- `scripts/audit_sources.py` : diagnostic initial de téléchargement et de structure.
- `tests/` : essais hors réseau et tests PostgreSQL en base synthétique isolée. `reports/data_audit/` contient les preuves.
- `assets/fluxivance-mark.svg` : proposition de symbole vectoriel interne, pas une marque déposée.

## Limites
Le réseau dépend de la configuration et des permissions ; aucune garantie de téléchargement. Vérifier nom de marque et domaine avant usage commercial. Les données restent soumises à leur propre licence ; aucune licence globale de projet n'est imposée par ce kit.
