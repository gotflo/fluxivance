# ADR 0001 : Développer l’observatoire pendant la collecte de G1

Décision du 4 décembre 2026, à la demande du titulaire.

**Modifiée le 7 décembre 2026 par l'[ADR 0005](0005-collecte-en-ligne.md)** : une collecte en ligne s'ajoute au worker local (point 1), et la base réelle passe à `0005_collecte_en_ligne` pendant G1, registre de prévision vide et porte fermée (point 3).

## Contexte

Les droits et le schéma du flux hospitalier ont été qualifiés pour Chicoutimi, Jonquière et La Baie. L’archive locale a commencé le 3 décembre. La revue de G1 exige sept jours de journaux et un examen de la couverture observée. Pendant cette acquisition, l’utilisateur a demandé d’avancer sur les autres composants de l’architecture et sur les visuels. [Audit des ressources](../../reports/data_audit/qualification.md) · [Feuille de route V6](../DEVELOPMENT_ROADMAP.md)

## Décision

1. **Maintenir un seul collecteur réel.** Le worker natif écrit les réponses du fournisseur dans l’archive locale et conserve les révisions dans PostgreSQL 16. La cadence et les règles de suspension s’appliquent aussi lors d’une reprise. L’API locale utilise un rôle de lecture pour servir les observations. [Guide de l’API](../../apps/api/README.md)
2. **Anticiper la réalisation technique.** Les écrans peuvent présenter les observations mesurées et l’état des sources. Le calendrier, l’assistant de consultation et les contrôles opérateur peuvent être testés localement. Les parcours de prévision et de validation restent en attente d’une première émission réelle. [Recette de l’observatoire](../../reports/observatoire/recette.md)
3. **Isoler les essais prédictifs.** Les tests de persistance, des naïfs saisonniers, des révisions et des scores utilisent des schémas dédiés dans `fluxivance_synthetic`. La base réelle de collecte reste sur `0003_contrat_requis` pendant G1. Les adaptateurs Chronos‑2 et TimesFM 2.5 sont vérifiés sur des sorties synthétiques. Le jalon G6 doit apporter la preuve d’une inférence réelle, de la consommation matérielle et de la comparaison avec les baselines. [Contrat des challengers](../../ml/deep/README.md)
4. **Préparer l’hébergement en attendant le compte personnel gratuit.** L’unique archive en exploitation réside sur le poste. La veille, l’arrêt du poste ou une interruption de la source peuvent créer des trous. La configuration Compose, le lot de sauvegarde et les procédures de restauration servent à préparer une future bascule. Aucune continuité de service sur un serveur distant n’est établie. [Guide d’infrastructure](../../infra/README.md)

## Conditions de passage

G1 reste ouvert jusqu’à l’examen des journaux, des lacunes et de la couverture par site. Les émissions réelles, leur évaluation prospective, puis les bilans à 30/60/90 jours suivent l’ordre fixé par V6. Les essais de contrats et les métriques calculées sur fixtures restent identifiés comme tels dans les résultats techniques.

Une bascule demande un hôte disponible sur le compte du titulaire et une restauration vérifiée sur cet hôte. Avant de démarrer le planificateur distant, arrêter le producteur précédent, identifier son dernier appel et respecter la prochaine échéance autorisée. Vérifier ensuite le premier lot, sa provenance et les révisions. Le contrôle T10 de charge et les essais de reprise et de persistance restent à exécuter sur le serveur cible. [Critères d’acceptation](../ACCEPTANCE_CRITERIA.md) · [Suivi F01–F24](../BACKLOG.md)
