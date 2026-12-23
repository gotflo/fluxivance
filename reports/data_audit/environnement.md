# Environnement de développement

**Relevé du 3 décembre 2026.** Le collecteur dispose de CPython 3.12.16 et d'un serveur PostgreSQL 16.16 local accessible en lecture. Un calcul sur le GPU NVIDIA a réussi via le pilote natif. La pile PyTorch GPU et les modèles V6 n'ont pas été installés ni évalués dans l'environnement projet. [Commandes, sorties, codes de retour et heures UTC](environnement.json)

## Machine et outils

| Ressource | Observation locale |
| --- | --- |
| Système | Windows 11 Famille, x64, build 26300 |
| Processeur | Intel Core i7-13620H, 10 cœurs et 16 processeurs logiques |
| RAM visible et libre | 15,71 Gio visibles, 1,17 Gio libres lors de la mesure |
| Volume du projet | 68,36 Gio de capacité et 37,08 Gio libres |
| Git, Node.js, npm, uv | 2.47.0.windows.1, v20.18.0, 11.3.0 et 0.13.12 |
| Conteneurs | Commandes Docker, Docker Compose et docker-compose absentes du PATH. Aucun des deux services Windows Docker interrogés n'a été trouvé. WSL utilise la version 2 par défaut et signale l'absence de distribution installée. Recette Compose bloquée. |
| Frontend et agent | Aucun manifeste npm à la racine lors de l'audit. Les commandes Ollama et llama-cli sont absentes du PATH. Web, tests navigateur et agent non exécutés. |

## Python et PostgreSQL

La commande `python` résout CPython 3.10.11. Le lanceur système répertorie également 3.11.9 et 3.13.0, ce dernier par défaut. Le projet utilise explicitement `.venv/Scripts/python.exe` en 3.12.16. Un paquet présent sur le Python système n'est donc pas une dépendance disponible pour le worker.

Les imports réels d'Alembic 1.20.1, APScheduler 3.11.3, HTTPX 0.28.1, psycopg 3.3.9, Pydantic 2.14.4 et SQLAlchemy 2.1.9 ont réussi dans le venv. Le fuseau America/Toronto se charge avec tzdata 2026.6. L'inventaire initial n'y a trouvé ni FastAPI, ni pandas, ni pytest, ni Playwright, ni la pile ML listée plus bas. Pytest 9.2.0 a ensuite été installé dans le venv pour la recette. [Résultat du test](pytest.txt) La version sur le Python 3.10 est documentée séparément dans le JSON. [Dépendances du collecteur](../../services/collectors/requirements.txt)

Le client `pg_isready` accepte une connexion sur la boucle locale, port 55432. Une requête en lecture par le rôle du collecteur confirme PostgreSQL 16.16, l'encodage UTF8 et une écoute limitée à 127.0.0.1. Au premier contrôle à 10 h 11 UTC, `current_setting('TimeZone')` a retourné `America/New_York` et `pg_settings` a désigné le fichier de configuration. Après correction, une nouvelle session du rôle du collecteur à **10:13:45 UTC** a retourné **UTC**, avec `source = database`. Le contrôle du fuseau de cette base est désormais **PASS**. Les deux sorties figurent dans la [preuve de connexion](environnement.json).

## GPU et CUDA

La RTX 4060 Laptop GPU annonce une capacité de calcul 8.9 et 8 188 Mio de mémoire vidéo. Au moment de l'interrogation, 111 Mio étaient utilisés. Le pilote NVIDIA 610.78 expose l'API CUDA 13.3 (`cuDriverGetVersion = 13030`). Le compilateur local est nvcc 11.8.89. Ces deux numéros décrivent des composants différents.

À 10:11:17 UTC, le venv a chargé un noyau PTX 7.8 ciblant sm_89. Le noyau a additionné 17 et 25, écrit le résultat dans quatre octets de mémoire GPU, puis le script a attendu sa fin et recopié **42** vers le CPU. **PASS** sur le chemin pilote, allocation, exécution et lecture. Le test utilise la bibliothèque système `nvcuda.dll`. [Script de vérification](../../scripts/audit_cuda.py), [API NVIDIA](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__EXEC.html)

Sur Python 3.10.11, PyTorch 2.13.0+cpu a également calculé 42 sur le CPU. Il rapporte `torch.version.cuda = None` et `torch.cuda.is_available() = False`. La capacité mémoire des modèles, le débit d'inférence, le fine-tuning et leur précision restent non mesurés.

## Compatibilité déclarée des dépendances ML

Les réponses HTTPS du registre PyPI ont été vérifiées pour CPython 3.12.16 sur Windows x86-64. Le contrôle compare `Requires-Python` et les étiquettes des fichiers wheel non retirés. L'empreinte SHA-256 de chaque réponse, le nom du wheel et l'URL de sa version sont dans le JSON. Les paquets n'ont pas été installés ensemble et la résolution de leurs dépendances transitives reste à tester.

| Paquet examiné | Version | Python déclaré | Wheel compatible publié sur PyPI |
| --- | --- | --- | --- |
| torch | 2.15.0 | 3.11 ou plus | Oui, Windows x64 |
| chronos-forecasting | 2.3.2 | 3.10 ou plus | Oui, indépendant de la plateforme |
| timesfm, client documenté pour le modèle 2.5 | 2.0.2 | 3.10 ou plus | Oui, indépendant de la plateforme |
| peft | 0.22.0 | 3.11.0 ou plus | Oui, indépendant de la plateforme |
| scikit-learn | 1.9.1 | 3.11 ou plus | Oui, Windows x64 |
| lightgbm | 4.7.0 | 3.10 ou plus | Oui, Windows x64 |
| xgboost | 3.4.1 | 3.12 ou plus | Oui, Windows x64 |
| mlflow | 3.18.0 | 3.10 ou plus | Oui, indépendant de la plateforme |
| transformers | 5.25.1 | 3.11.0 ou plus | Oui, indépendant de la plateforme |
| langgraph | 1.2.25 | 3.10 ou plus | Oui, indépendant de la plateforme |
| llama-cpp-python | 0.3.38 | 3.8 ou plus | Aucun wheel compatible sur la fiche PyPI interrogée |

TimesFM requiert une attention particulière au choix du modèle. Le dernier paquet proposé par PyPI était 3.0.2. Le client 2.0.2 documente explicitement le chargement de TimesFM 2.5, imposé par V6. La compatibilité binaire de PyTorch CUDA devra être vérifiée avec la distribution GPU choisie. [Fiche versionnée de TimesFM 2.0.2](https://pypi.org/project/timesfm/2.0.2/), [Projet TimesFM](https://github.com/google-research/timesfm), [Installation officielle de PyTorch](https://pytorch.org/get-started/locally/)

## Réseau et reproduction

Les douze consultations PyPI (onze paquets et une version supplémentaire de TimesFM) ont retourné des métadonnées JSON par HTTPS avec la vérification TLS par défaut. Les téléchargements hospitaliers, météorologiques et routiers ainsi que les limites de chaque origine font l'objet du [rapport de qualification des sources](qualification.md). Aucun poids de modèle, service cloud ou compte payant n'a été utilisé pour cet inventaire.

Depuis la racine du projet, sous PowerShell, les deux commandes suivantes reproduisent le relevé complet ou uniquement l'addition CUDA. Le premier script requiert le paquet `packaging`, disponible en version 24.2 dans le Python 3.10 utilisé pour l'audit. Sa sortie contient les arguments exacts de chaque commande système et de chaque requête locale.

```powershell
python -X utf8 scripts/audit_environment.py
.\.venv\Scripts\python.exe -X utf8 scripts/audit_cuda.py
```
