# Challengers hospitaliers hors ligne

Chronos-2 et TimesFM 2.5 disposent d'adaptateurs univariés pour le protocole expérimental. Ils lisent le même instantané que les références naïves. Le collecteur ne les charge pas. Les adaptateurs ne possèdent aucun accès à PostgreSQL et n'inscrivent aucune prévision.

## Entrées et résultats

`Challenger.load("chronos2", dossier)` et `Challenger.load("timesfm25", dossier)` vérifient le fichier de configuration, la taille et le SHA-256 des poids, puis la version du client Python. Le dossier local doit contenir les deux fichiers officiels, éventuellement accompagnés de notices. Le chargement Chronos utilise le chemin local, interdit le code distant et exige les safetensors. TimesFM charge directement le fichier local avec sa méthode PyTorch et traite les fenêtres par lots de 32. Le paramètre `device` (`cpu` par défaut, ou `cuda`) place Chronos ; TimesFM prend seul le GPU quand il en trouve un. Les identifiants de dépôt, révisions, versions et empreintes attendues se trouvent dans le [manifeste](checkpoints.json).

La méthode `forecast(snapshot, context_hours=168, horizon=3, generated_at=instant_utc)` vérifie les instants et conserve l'ordre horaire UTC. Les contextes admis sont 24, 72 et 168 heures. Les horizons admis sont 1, 3, 6, 12 et 24 heures, les deux derniers restant expérimentaux selon V6. Un relevé périmé, une origine manquante ou une cible déjà passée interrompt le calcul. Chronos reçoit les heures manquantes sous forme de NaN. La méthode publique de TimesFM 2.0.2 interpole les NaN en interne. L'adaptateur refuse donc les fenêtres incomplètes.

La méthode `quantiles(fenêtres, horizon)` sert le banc d'essai : elle reçoit un lot de fenêtres horaires et rend q10, q50 et q90 pour chacune, ou une abstention. `forecast` s'appuie sur elle, si bien que le comparatif et l'émission passent par le même code.

Chaque résultat contient le quantile médian comme point, les quantiles q10 et q90, l'unité, l'heure cible, l'empreinte des entrées et la révision des poids. Les quantiles doivent être finis et ordonnés. La correction préalable à toute évaluation ramène une sortie négative à zéro pour ces trois cibles non négatives. Les pourcentages d'occupation supérieurs à 100 sont conservés. Le risque reste vide jusqu'à calibration.

## Vérifications réalisées

Les métadonnées publiques et les deux fichiers de configuration ont été lus sur les révisions exactes. Les méthodes, leurs paramètres et leurs dimensions de sortie ont été examinés dans les wheels PyPI des deux clients. [Révision Chronos-2](https://huggingface.co/amazon/chronos-2/tree/29ec3766d36d6f73f0696f85560a422f50e8498c), [Révision TimesFM 2.5](https://huggingface.co/google/timesfm-2.5-200m-pytorch/tree/1d952420fba87f3c6dee4f240de0f1a0fbc790e3), [Client Chronos](https://pypi.org/project/chronos-forecasting/2.3.2/), [Client TimesFM](https://pypi.org/project/timesfm/2.0.2/)

**12 décembre 2026, comparatif G6.** Les poids ont été téléchargés à ces révisions ; leur taille et leurs SHA-256 concordent avec le manifeste. Les deux modèles ont tourné avec les vrais clients sur la RTX 4060 du poste (PyTorch 2.11.0, CUDA 12.8), sur les archives historiques qualifiées et sur les mêmes origines que les baselines. Résultats, mémoire et temps de calcul : [rapport du comparatif rétrospectif](../../reports/backtest/retrospectif_20261212/README.md).

**30 décembre 2026, mise à jour de sécurité.** PyTorch 2.13.0 (CUDA 13.0), filelock 4.3.0 et setuptools 84.1.0 remplacent des versions touchées par des failles publiées. Le comparatif des patients en attente, refait avec le code du 12 décembre, redonne les 1 233 nombres publiés à un millionième près. Avec le code actuel, les erreurs moyennes des trois mesures sont les mêmes. Les adaptateurs du 29 décembre, relus sur la même mesure, donnent aussi les mêmes résultats, et trois apprentissages courts de 200 étapes partent de la même perte et vont au bout.

Les tests de contrat restent synthétiques : ils exercent les deux adaptateurs avec des doubles de bibliothèque, les arguments de chargement local, la détection de poids altérés, les masques, la chronologie, les formes, les quantiles, les lots et le téléchargement épinglé.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_deep_contract.py
```

## Installer l'environnement et les poids

Les bibliothèques du comparatif vivent dans un environnement séparé de celui du collecteur. Les versions testées sont verrouillées dans [requirements.txt](requirements.txt), à partir de [requirements.in](requirements.in).

```powershell
data\tooling\uv\bin\uv.exe venv data\tooling\ml-venv --python data\tooling\python\cpython-3.12-windows-x86_64-none\python.exe
data\tooling\uv\bin\uv.exe pip install --index-strategy unsafe-best-match --python data\tooling\ml-venv\Scripts\python.exe -r ml\deep\requirements.txt
python -m scripts.fetch_checkpoints
```

L'option `--index-strategy` laisse uv chercher chaque bibliothèque dans les deux index : sans elle, il s'arrête à celui de PyTorch, qui n'a pas toutes les versions.

La dernière commande dépose environ 1,4 Go dans `data/models` (hors Git) et vérifie chaque fichier. Un dossier déjà conforme n'est pas retéléchargé.

## Adapter Chronos-2

[`lora.py`](lora.py) apprend un petit adaptateur sur toutes les urgences des archives, sans toucher aux poids d'origine. L'adaptateur va dans `data/models/lora`, hors de Git, et son empreinte est vérifiée avant usage. L'[étude du 29 décembre](../../reports/backtest/adaptation_20261229/README.md) donne les commandes, la règle de décision et les résultats : l'adaptation aide Chronos-2, sans le faire passer assez devant LightGBM.

## Contrôles restants

- Calibrer les intervalles de TimesFM, comme ceux de Chronos-2 dans l'étude (F17).
- Mesurer le temps d'un appel isolé et la mémoire sans carte graphique, avant toute mise en ombre. La machine en ligne, avec 1 Go de mémoire, ne peut pas charger ces modèles.
