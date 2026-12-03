# Fluxivance : kit de démarrage V6.0
**Predictive Healthcare Intelligence**
*L’intelligence qui anticipe les flux hospitaliers.*

Observer · Comprendre · Anticiper · Vérifier.

Projet indépendant, générique, avec Saguenay comme premier cas d'application. Ce ZIP est un **kit de spécifications et de diagnostic**, pas une application déjà développée. Aucun modèle n'est entraîné et aucune collecte n'est lancée par ce kit seul.

## Démarrage (Windows, PowerShell ou terminal)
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
- `config/sources.yaml` : YAML compatible JSON, URLs, attentes de format, sources désactivées par défaut ; aucun champ de licence ne vaut une décision juridique.
- `scripts/audit_sources.py` : diagnostic initial de téléchargement et de structure.
- `tests/test_audit_sources.py` : tests hors réseau ; `reports/data_audit/` : emplacement des preuves (aucun relevé réel préchargé).
- `assets/fluxivance-mark.svg` : proposition de symbole vectoriel interne, pas une marque déposée.

## Limites
Le réseau dépend de la configuration et des permissions ; aucune garantie de téléchargement. Vérifier nom de marque et domaine avant usage commercial. Les données restent soumises à leur propre licence ; aucune licence globale de projet n'est imposée par ce kit.
