# ADR 0008 : G1 accepté sur l'archive réelle, porte des prévisions ouverte

Décision du 20 décembre 2026, prise par le titulaire et confirmée au vu des chiffres ci-dessous. **Modifie le critère de G1** : une fenêtre de 168 heures pleines n'est plus exigée.

## Constats au 20 décembre 2026

Contrôle de la base en service sur la VM, le 20 décembre à 08 h 57 UTC, fenêtre du 13 décembre à 08 h au 20 décembre à 08 h UTC. Les chiffres sont les mêmes pour les trois hôpitaux.

| Élément | Valeur |
| --- | --- |
| Échéances de 15 minutes manquées par le collecteur | 0 |
| Captures brutes, intégrité | 1 819, PASS |
| Heures avec un lot | 165 sur 168 |
| Heures avec l'occupation des civières | 165 sur 168 |
| Heures avec les patients en attente et présents | 122 sur 168 |

- **Trois heures sans lot** (16, 17 et 18 décembre). Le collecteur a interrogé la source 7 ou 8 fois dans l'heure suivante ; elle renvoyait encore le lot précédent.
- **Des lots sans nombre de patients.** Dans ces lots, les deux comptes sont vides pour tous les hôpitaux de la réponse, pas seulement ceux du territoire : 28 heures de suite du 13 décembre à 10 h au 14 décembre à 13 h UTC, puis presque chaque jour vers 10 h et 11 h UTC (5 h et 6 h à Saguenay). L'occupation, elle, est publiée.
- **Des valeurs retirées après coup.** Les 13, 15, 16, 17, 18 et 19 décembre, le lot de 09 h 50 UTC a d'abord porté les comptes, puis a été republié sans eux vers 11 h UTC. Ces six heures comptent parmi les trous : la dernière révision fait foi. Les deux sont conservées.

Ces trous viennent du fournisseur. Attendre ne les supprimerait pas : une semaine sans aucun trou n'est jamais arrivée depuis le début de la collecte suivie.

## Décision

1. **G1 est accepté.** La collecte est continue, l'archive est intègre et les interruptions sont expliquées.
2. **La porte s'ouvre** : `forecasting.enabled` passe à vrai dans [`config/sources.yaml`](../../config/sources.yaml), avec la référence de cette décision. Le service de prévision refuse de travailler sans elle.
3. **Un trou reste un trou.** Aucune valeur n'est reconstituée. Sans valeur à l'origine, la prévision est une abstention inscrite au registre.
4. **Le contrôle horaire continue** et montre désormais les heures avec une valeur pour chaque mesure, en plus des heures avec un lot. Le résultat de son calcul reste affiché à côté de la décision.

## Conséquences

- Les prévisions restent expérimentales. Elles seront jugées sur leurs échéances réelles, avec bilans à 30, 60 et 90 jours.
- Les patients en attente et présents auront plus d'abstentions que l'occupation, surtout au petit matin.
- Les modèles simples de la première version exigeaient 168 heures sans trou : ils s'abstiendraient presque toujours. L'[ADR 0009](0009-modeles-en-ombre.md) les remplace.
- Pour refermer la porte : remettre `forecasting.enabled` à faux. Les prévisions déjà inscrites restent consultables.

[ADR 0001 développement pendant G1](0001-developpement-pendant-g1.md), [ADR 0007 exploitation sans poste](0007-exploitation-sans-poste.md), [critères d'acceptation](../ACCEPTANCE_CRITERIA.md)
