# Challengers hospitaliers hors ligne

Chronos-2 et TimesFM 2.5 disposent d’adaptateurs univariés pour le protocole expérimental. Ils lisent le même instantané que les références naïves. Le collecteur ne les charge pas. Les adaptateurs ne possèdent aucun accès à PostgreSQL et n’inscrivent aucune prévision.

## Entrées et résultats

`Challenger.load("chronos2", dossier)` et `Challenger.load("timesfm25", dossier)` vérifient le fichier de configuration, la taille et le SHA-256 des poids, puis la version du client Python. Le dossier local doit contenir les deux fichiers officiels, éventuellement accompagnés de notices. Le chargement Chronos utilise le chemin local, interdit le code distant et exige les safetensors. TimesFM charge directement le fichier local avec sa méthode PyTorch. Les identifiants de dépôt, révisions, versions et empreintes attendues se trouvent dans le [manifeste](checkpoints.json).

La méthode `forecast(snapshot, context_hours=168, horizon=3, generated_at=instant_utc)` vérifie les instants et conserve l’ordre horaire UTC. Les contextes admis sont 24, 72 et 168 heures. Les horizons admis sont 1, 3, 6, 12 et 24 heures, les deux derniers restant expérimentaux selon V6. Un relevé périmé, une origine manquante ou une cible déjà passée interrompt le calcul. Chronos reçoit les heures manquantes sous forme de NaN. La méthode publique de TimesFM 2.0.2 interpole les NaN en interne. L’adaptateur refuse donc les fenêtres incomplètes.

Chaque résultat contient le quantile médian comme point, les quantiles q10 et q90, l’unité, l’heure cible, l’empreinte des entrées et la révision des poids. Les quantiles doivent être finis et ordonnés. La correction préalable à toute évaluation ramène une sortie négative à zéro pour ces trois cibles non négatives. Les pourcentages d’occupation supérieurs à 100 sont conservés. Le risque reste vide jusqu’à calibration.

## Vérifications réalisées

Les métadonnées publiques et les deux fichiers de configuration ont été lus sur les révisions exactes. Les empreintes des poids dans le manifeste sont celles annoncées par le stockage LFS des éditeurs. Elles seront confrontées aux octets locaux uniquement lors du chargement en G6. Les méthodes, leurs paramètres et leurs dimensions de sortie ont été examinés dans les wheels PyPI des deux clients. Les classes TimesFM 2.5 et les déciles ont été contrôlés dans le client 2.0.2. [Révision Chronos-2](https://huggingface.co/amazon/chronos-2/tree/29ec3766d36d6f73f0696f85560a422f50e8498c) · [Révision TimesFM 2.5](https://huggingface.co/google/timesfm-2.5-200m-pytorch/tree/1d952420fba87f3c6dee4f240de0f1a0fbc790e3) · [Client Chronos](https://pypi.org/project/chronos-forecasting/2.3.2/) · [Client TimesFM](https://pypi.org/project/timesfm/2.0.2/)

La commande de recette ci-dessous utilise cinq tests synthétiques. Ils exercent les deux adaptateurs avec des doubles de bibliothèque, les arguments de chargement local, la détection de poids altérés, les masques, la chronologie, les formes et les quantiles. Aucun poids réel n’a été téléchargé ou chargé. Aucune performance prédictive n’a été mesurée.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_deep_contract.py
```

## Contrôles restant au jalon G6

Tester les dépendances ML ensemble dans un environnement dédié, vérifier les poids locaux contre les SHA-256, exécuter chaque architecture sur une fixture avec le client réel, mesurer la mémoire CPU/GPU et la latence. La comparaison avec les baselines exige des séries admissibles et les mêmes origines, horizons, sites et règles de disponibilité. La calibration, l’adaptation LoRA et toute promotion relèvent des critères de l’annexe B.
