# Contribuer à Fluxivance

Merci de votre intérêt. Ce guide dit comment installer le projet, proposer un changement et respecter les quelques règles qui protègent les données.

## Installer

Suivre « Démarrer en local » dans le [README](README.md#5-démarrer-en-local). Pour lancer les tests de base de données, il faut un PostgreSQL 16 local et une base vide nommée `fluxivance_synthetic`. Les paquets à ajouter sont dans la section [Tests](README.md#6-tests) du README, et les variables `PGHOST`, `PGPORT` et `PGUSER` disent où joindre la base. Aucun test ne touche à l'archive réelle.

## Proposer un changement

1. Ouvrir un ticket pour un défaut ou une idée. Pour un changement important, en parler avant de coder.
2. Partir de `main`, sur une branche courte.
3. Garder un changement par demande, avec ses tests.
4. Vérifier que tout passe :

```powershell
$env:PGDATABASE = "fluxivance_synthetic"
.\.venv\Scripts\python.exe -m pytest tests scripts/cloud -q -rs -p no:cacheprovider
cd apps/web; npm test; npx tsc --noEmit; npm run build; cd ../..
```

5. Ajouter une entrée au [journal](CHANGELOG.md) : ce qui change et pourquoi, en phrases courtes.

Les messages de commit sont en français, à l'infinitif, avec une première ligne de 78 caractères au plus.

## Règles de données

- Seulement des données publiques et agrégées. Jamais de dossier médical, même anonymisé.
- Une nouvelle source passe par la [qualification](docs/DATA_SOURCES.md#ajouter-une-source) avant d'être utilisée. Une adresse qui répond n'est pas une permission.
- Respecter les limites de chaque site. Ne contourner ni blocage, ni authentification.
- Aucun mot de passe, jeton ou lien de stockage dans le code, les journaux ou les exemples.
- Les données fabriquées pour les tests s'appellent « synthétiques » partout où elles paraissent. Elles n'entrent dans aucun tableau de résultats.

## Règles de calcul

- Les heures sont stockées en UTC et affichées en heure de l'Est.
- Pour toute prévision : `known_at <= cutoff_at <= generated_at < target_at`.
- Une valeur absente reste absente. Elle ne devient ni zéro, ni une moyenne.
- Les prévisions, les révisions et les évaluations s'ajoutent. Elles ne se modifient pas.
- La période de test ne sert jamais à régler un modèle.
- Un résultat défavorable se publie comme les autres.

## Règles d'interface

- Pas de classement entre hôpitaux, pas de couleur qui juge une valeur.
- Tout graphique a un tableau équivalent et reste lisible au clavier.
- Le site ne charge rien d'un tiers.
- Les couleurs et les durées viennent de [`tokens.css`](apps/web/src/design/tokens.css).

## Décisions

Un choix qui change un engagement, une dépense, un droit ou le périmètre s'écrit dans [`docs/decisions`](docs/decisions) : contexte, décision, conséquences. On n'efface pas une décision, on la remplace par une nouvelle.

## Hors du périmètre

Triage, diagnostic, conseil sur le lieu de soins et temps d'attente individuel. Une proposition qui va dans ce sens sera refusée.
