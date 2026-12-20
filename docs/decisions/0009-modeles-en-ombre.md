# ADR 0009 : LightGBM en ombre et modèles simples tolérants aux trous

Décision du 20 décembre 2026. Aucun coût ni droit n'est modifié.

## Contexte

- LightGBM est le meilleur modèle du [comparatif rétrospectif](../../reports/backtest/apprentissage_classique_20261212/README.md), mais ce résultat repose sur des archives dont l'heure de publication est reconstituée. V6 demande une confirmation sur des prévisions réelles avant de désigner un champion.
- Les naïfs `daily-naive-v1` et `weekly-naive-v1` exigent 168 heures sans aucun trou. Le fournisseur publie presque chaque jour des lots sans nombre de patients ([ADR 0008](0008-ouverture-g1.md)) : ces modèles s'abstiendraient presque toujours.

## Décision

1. **Mode ombre.** Un modèle en ombre émet aux mêmes origines que les modèles simples, dans le même registre en ajout seulement, et ses échéances sont vérifiées de la même façon. Ses prévisions n'apparaissent ni sur les écrans de prévision, ni dans les réponses de l'assistant. Ses scores, eux, sont publiés avec la mention « en ombre ». Une fois l'échéance passée, ses prévisions peuvent être relues par l'API, demandées par le nom du modèle et marquées « shadow », pour que chacun puisse refaire les scores.
2. **Un paquet par apprentissage.** `python -m ml.classical.train` écrit un répertoire immuable : un fichier par modèle, un manifeste avec les empreintes, les versions des bibliothèques, l'empreinte des données et le commit du code. Le nom de la version contient l'empreinte du manifeste et s'inscrit au registre des modèles.
3. **Contrôles avant chaque passage** : empreinte du manifeste et de tous les fichiers, version de LightGBM, version des variables. Sont aussi refusés un modèle appris sur des données postérieures à l'heure de coupure et, en service, un modèle appris sur des données synthétiques. L'apprentissage sur données réelles exige un code validé dans Git.
4. **L'ombre ne gêne jamais le service.** Elle passe après les modèles simples et après la vérification des échéances. Un paquet absent ou altéré est signalé dans le journal, sans rien bloquer. Le service est un conteneur à part, limité à 320 Mo de mémoire (90 Mo mesurés sur le poste avec les 81 fichiers de modèles chargés).
5. **Réapprentissage chaque semaine**, car LightGBM sous-estime quand le niveau monte. Les versions successives sont évaluées ensemble : c'est le modèle réappris régulièrement qui est jugé. Une seule version émet à chaque origine, même si le paquet est remplacé entre deux relevés.
6. **Naïfs en version 2.** `daily-naive-v2` et `weekly-naive-v2` exigent seulement l'heure de référence (la veille ou la semaine passée), la règle déjà appliquée dans le comparatif G6. Si elle manque, ils s'abstiennent. La version 1 reste au registre, sans être émise.

## Rejeu avant la mise en ombre

Un modèle appris au 13 décembre, rejoué sur les relevés reçus du 13 au 20, ne fait pas mieux que le dernier relevé connu à 1 et 3 heures ; à 6 heures, il réduit l'erreur de 10 % par rapport à ce relevé et de 6 % par rapport au meilleur modèle simple, avec des intervalles trop étroits ([rapport](../../reports/backtest/rejeu_20261220/README.md)). Le comparatif rétrospectif était plus favorable. Cela confirme le choix de l'ombre : aucun affichage avant des preuves prospectives.

## Passage en champion

Promotion manuelle, après des échéances réelles en nombre suffisant et un gain sur le meilleur modèle simple. D'ici là, le point de référence du service reste le dernier relevé connu.

[Guide du modèle](../../ml/classical/README.md), [service de prévision](../../infra/README.md)
