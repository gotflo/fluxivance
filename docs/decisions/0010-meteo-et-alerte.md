# ADR 0010 : pas de météo en service, alerte de dépassement désactivée

Décision du 23 décembre 2026. Aucun coût, droit ni engagement n'est modifié : V6 prévoit pour ces deux fonctions une activation motivée ou un refus motivé.

## Contexte

- **Météo (F08).** Les relevés horaires d'Environnement et Changement climatique Canada (ECCC) à Bagotville sont libres d'utilisation et propres ([qualification](../../reports/data_audit/meteo/qualification.md)). Restait à savoir s'ils améliorent les prévisions, avant de construire un connecteur et de le surveiller sept jours.
- **Alerte (F21).** V6 demande d'étudier une alerte qui donne la probabilité que l'occupation des civières dépasse 100 %, avec son score de Brier et ses faux positifs.

Dans les deux cas, la règle de décision était écrite dans le code avant le calcul.

## Décision

1. **Pas de connecteur météo en service.** Aux horizons du service (1, 3 et 6 heures), la météo fait mieux dans 1 cas sur 27, jeu égal dans 25 et moins bien dans 1. L'erreur est multipliée par 1,002 au test. Il fallait au moins 2 % d'erreur en moins ([mesure](../../reports/backtest/ablations_20261223/README.md)).
2. **L'alerte reste désactivée partout, et rien ne s'affiche.** Une seule combinaison sur neuf remplit la règle, Jonquière à 1 heure. À son seuil, elle n'annonce aucun des 23 dépassements qui n'avaient pas encore commencé : elle confirme ce qui se voit déjà ([mesure](../../reports/backtest/alerte_20261223/README.md)).
3. **Le modèle en ombre ne change pas.** Le calendrier est le seul groupe de variables nettement utile : sans lui, l'erreur monte de 6 %. Les retards longs, les deux autres hôpitaux et la météo ne se distinguent pas du hasard d'apprentissage.

## Quand revoir ces choix

- **Météo** : après l'hiver. Les données étudiées ne descendent pas sous -12,7 °C ; ni grand froid, ni tempête, ni verglas n'ont été mesurés.
- **Alerte** : au bilan du 20 janvier 2027 ou au suivant, sur les prévisions scellées avant leur échéance, dont la probabilité se tire de q10, q50 et q90 déjà inscrits au registre. Avant de les lire, ajouter à la règle une condition sur les dépassements annoncés d'avance, et trancher le cas du taux à 100 % juste.

## Limites

Les deux mesures sont rétrospectives, sur 23 jours de novembre déjà utilisés au comparatif du 12 décembre. Elles suffisent pour ne pas activer, pas pour conclure que la météo ou une alerte ne serviront jamais.
