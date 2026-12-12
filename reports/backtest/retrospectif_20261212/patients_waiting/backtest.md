# Backtest rolling-origin : boussole_archive_e63d96a438fb7eb1.csv (boussole) + github_archive_ef1d703a332a4277.csv (github)

Disponibilité : **reconstructed**. Généré le 2026-12-12T22:17:12.060010+00:00. Résultats rétrospectifs : ils ne valident aucune prévision prospective.

Archives réunies heure par heure : 51218394 (1490 heures en double, 0 conflit(s)), 51224541 (1490 heures en double, 0 conflit(s)), 51221364 (1490 heures en double, 0 conflit(s)).

- chronos2 : amazon/chronos-2 à la révision `29ec3766d36d`, chronos-forecasting 2.3.2, cuda, chargement 5.7 s, 0.9 ms par fenêtre sur 7420 fenêtres, poids 456 Mo en mémoire GPU, pic de calcul 185 Mo.
- timesfm25 : google/timesfm-2.5-200m-pytorch à la révision `1d952420fba8`, timesfm 2.0.2, cuda, chargement 3.5 s, 3.8 ms par fenêtre sur 7420 fenêtres, poids 882 Mo en mémoire GPU, pic de calcul 72 Mo.

## 51218394 · patients_waiting

2723 heures, couverture 97.7%, 885 couples (origine, horizon) appariés en test.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| chronos2 | 1 | 177 | 2.45 | 3.22 | +0.01 | 0.80 | 80.2% | 0.839 |
| chronos2 | 3 | 177 | 4.49 | 5.62 | +0.10 | 1.43 | 74.6% | 0.700 |
| chronos2 | 6 | 177 | 6.46 | 8.17 | +0.33 | 2.07 | 69.5% | 0.586 |
| chronos2 | 12 | 177 | 8.10 | 10.35 | +0.37 | 2.57 | 67.2% | 0.495 |
| chronos2 | 24 | 177 | 8.44 | 10.59 | +0.01 | 2.67 | 68.9% | 0.830 |
| daily-naive-v1 | 1 | 177 | 10.71 | 13.58 | +0.68 | 5.35 | s.o. | 3.672 |
| daily-naive-v1 | 3 | 177 | 10.80 | 13.66 | +0.59 | 5.40 | s.o. | 1.684 |
| daily-naive-v1 | 6 | 177 | 10.82 | 13.67 | +0.47 | 5.41 | s.o. | 0.983 |
| daily-naive-v1 | 12 | 177 | 10.49 | 13.48 | +0.09 | 5.24 | s.o. | 0.640 |
| daily-naive-v1 | 24 | 177 | 10.17 | 13.24 | -0.14 | 5.08 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 177 | 10.71 | 13.58 | +0.68 | 3.63 | 62.1% | 3.672 |
| daily-naive-v1+conformal80 | 3 | 177 | 10.80 | 13.66 | +0.59 | 3.66 | 61.0% | 1.684 |
| daily-naive-v1+conformal80 | 6 | 177 | 10.82 | 13.67 | +0.47 | 3.66 | 61.0% | 0.983 |
| daily-naive-v1+conformal80 | 12 | 177 | 10.49 | 13.48 | +0.09 | 3.58 | 63.8% | 0.640 |
| daily-naive-v1+conformal80 | 24 | 177 | 10.17 | 13.24 | -0.14 | 3.50 | 65.0% | 1.000 |
| persistence-v1 | 1 | 177 | 2.92 | 3.81 | -0.09 | 1.46 | s.o. | 1.000 |
| persistence-v1 | 3 | 177 | 6.41 | 7.99 | -0.11 | 3.21 | s.o. | 1.000 |
| persistence-v1 | 6 | 177 | 11.02 | 13.56 | +0.10 | 5.51 | s.o. | 1.000 |
| persistence-v1 | 12 | 177 | 16.38 | 19.51 | +0.85 | 8.19 | s.o. | 1.000 |
| persistence-v1 | 24 | 177 | 10.17 | 13.24 | -0.14 | 5.08 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 177 | 2.92 | 3.81 | -0.09 | 0.93 | 85.9% | 1.000 |
| persistence-v1+conformal80 | 3 | 177 | 6.41 | 7.99 | -0.11 | 1.98 | 79.7% | 1.000 |
| persistence-v1+conformal80 | 6 | 177 | 11.02 | 13.56 | +0.10 | 3.32 | 75.1% | 1.000 |
| persistence-v1+conformal80 | 12 | 177 | 16.38 | 19.51 | +0.85 | 4.75 | 73.4% | 1.000 |
| persistence-v1+conformal80 | 24 | 177 | 10.17 | 13.24 | -0.14 | 3.50 | 65.0% | 1.000 |
| timesfm25 | 1 | 177 | 2.56 | 3.32 | +0.22 | 0.82 | 80.2% | 0.879 |
| timesfm25 | 3 | 177 | 4.38 | 5.60 | +0.78 | 1.41 | 79.1% | 0.683 |
| timesfm25 | 6 | 177 | 6.35 | 8.12 | +1.29 | 2.04 | 74.6% | 0.577 |
| timesfm25 | 12 | 177 | 7.20 | 9.34 | +1.03 | 2.29 | 78.0% | 0.440 |
| timesfm25 | 24 | 177 | 7.80 | 10.11 | -0.33 | 2.54 | 74.0% | 0.767 |
| weekly-naive-v1 | 1 | 177 | 7.12 | 9.29 | +0.27 | 3.56 | s.o. | 2.444 |
| weekly-naive-v1 | 3 | 177 | 7.08 | 9.26 | +0.31 | 3.54 | s.o. | 1.105 |
| weekly-naive-v1 | 6 | 177 | 7.01 | 9.21 | +0.38 | 3.51 | s.o. | 0.636 |
| weekly-naive-v1 | 12 | 177 | 7.07 | 9.25 | +0.63 | 3.54 | s.o. | 0.432 |
| weekly-naive-v1 | 24 | 177 | 7.25 | 9.37 | +0.51 | 3.62 | s.o. | 0.713 |
| weekly-naive-v1+conformal80 | 1 | 177 | 7.12 | 9.29 | +0.27 | 2.26 | 84.7% | 2.444 |
| weekly-naive-v1+conformal80 | 3 | 177 | 7.08 | 9.26 | +0.31 | 2.25 | 84.7% | 1.105 |
| weekly-naive-v1+conformal80 | 6 | 177 | 7.01 | 9.21 | +0.38 | 2.24 | 84.7% | 0.636 |
| weekly-naive-v1+conformal80 | 12 | 177 | 7.07 | 9.25 | +0.63 | 2.26 | 84.2% | 0.432 |
| weekly-naive-v1+conformal80 | 24 | 177 | 7.25 | 9.37 | +0.51 | 2.29 | 84.2% | 0.713 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| chronos2 | 1 | persistence-v1 | 177 | 2.45 | 2.92 | 0.839 | [-0.75 ; -0.27] |
| chronos2 | 3 | persistence-v1 | 177 | 4.49 | 6.41 | 0.700 | [-2.90 ; -0.70] |
| chronos2 | 6 | daily-naive-v1 | 177 | 6.46 | 10.82 | 0.597 | [-6.66 ; -1.84] |
| chronos2 | 12 | daily-naive-v1 | 177 | 8.10 | 10.49 | 0.773 | [-4.07 ; -0.62] |
| chronos2 | 24 | daily-naive-v1 | 177 | 8.44 | 10.17 | 0.830 | [-3.94 ; -0.81] |
| timesfm25 | 1 | persistence-v1 | 177 | 2.56 | 2.92 | 0.879 | [-0.54 ; -0.13] |
| timesfm25 | 3 | persistence-v1 | 177 | 4.38 | 6.41 | 0.683 | [-2.97 ; -0.85] |
| timesfm25 | 6 | daily-naive-v1 | 177 | 6.35 | 10.82 | 0.587 | [-6.63 ; -1.96] |
| timesfm25 | 12 | daily-naive-v1 | 177 | 7.20 | 10.49 | 0.687 | [-5.06 ; -1.30] |
| timesfm25 | 24 | daily-naive-v1 | 177 | 7.80 | 10.17 | 0.767 | [-4.62 ; -1.81] |

## 51224541 · patients_waiting

2723 heures, couverture 98.1%, 1872 couples (origine, horizon) appariés en test.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| chronos2 | 1 | 376 | 1.82 | 2.35 | -0.06 | 0.59 | 80.1% | 0.982 |
| chronos2 | 3 | 374 | 3.33 | 4.14 | -0.25 | 1.03 | 79.4% | 0.909 |
| chronos2 | 6 | 374 | 4.42 | 5.78 | -0.57 | 1.41 | 74.3% | 0.795 |
| chronos2 | 12 | 374 | 4.97 | 6.58 | -0.72 | 1.62 | 80.5% | 0.673 |
| chronos2 | 24 | 374 | 5.51 | 7.02 | -0.63 | 1.74 | 84.0% | 0.889 |
| daily-naive-v1 | 1 | 376 | 6.47 | 8.36 | -0.88 | 3.23 | s.o. | 3.489 |
| daily-naive-v1 | 3 | 374 | 6.46 | 8.36 | -0.84 | 3.23 | s.o. | 1.761 |
| daily-naive-v1 | 6 | 374 | 6.44 | 8.34 | -0.67 | 3.22 | s.o. | 1.158 |
| daily-naive-v1 | 12 | 374 | 6.29 | 8.05 | -0.20 | 3.14 | s.o. | 0.851 |
| daily-naive-v1 | 24 | 374 | 6.20 | 7.90 | +0.58 | 3.10 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 376 | 6.47 | 8.36 | -0.88 | 2.08 | 79.3% | 3.489 |
| daily-naive-v1+conformal80 | 3 | 374 | 6.46 | 8.36 | -0.84 | 2.08 | 79.4% | 1.761 |
| daily-naive-v1+conformal80 | 6 | 374 | 6.44 | 8.34 | -0.67 | 2.07 | 80.2% | 1.158 |
| daily-naive-v1+conformal80 | 12 | 374 | 6.29 | 8.05 | -0.20 | 1.98 | 81.3% | 0.851 |
| daily-naive-v1+conformal80 | 24 | 374 | 6.20 | 7.90 | +0.58 | 1.92 | 82.6% | 1.000 |
| persistence-v1 | 1 | 376 | 1.85 | 2.46 | -0.01 | 0.93 | s.o. | 1.000 |
| persistence-v1 | 3 | 374 | 3.67 | 4.69 | -0.08 | 1.83 | s.o. | 1.000 |
| persistence-v1 | 6 | 374 | 5.57 | 7.19 | -0.04 | 2.78 | s.o. | 1.000 |
| persistence-v1 | 12 | 374 | 7.39 | 9.41 | +0.29 | 3.69 | s.o. | 1.000 |
| persistence-v1 | 24 | 374 | 6.20 | 7.90 | +0.58 | 3.10 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 376 | 1.85 | 2.46 | -0.01 | 0.60 | 85.4% | 1.000 |
| persistence-v1+conformal80 | 3 | 374 | 3.67 | 4.69 | -0.08 | 1.15 | 86.4% | 1.000 |
| persistence-v1+conformal80 | 6 | 374 | 5.57 | 7.19 | -0.04 | 1.78 | 80.7% | 1.000 |
| persistence-v1+conformal80 | 12 | 374 | 7.39 | 9.41 | +0.29 | 2.31 | 82.9% | 1.000 |
| persistence-v1+conformal80 | 24 | 374 | 6.20 | 7.90 | +0.58 | 1.92 | 82.6% | 1.000 |
| timesfm25 | 1 | 376 | 1.82 | 2.33 | -0.04 | 0.59 | 84.8% | 0.984 |
| timesfm25 | 3 | 374 | 3.24 | 4.03 | -0.19 | 1.00 | 83.2% | 0.885 |
| timesfm25 | 6 | 374 | 4.38 | 5.62 | -0.26 | 1.38 | 79.4% | 0.787 |
| timesfm25 | 12 | 374 | 4.83 | 6.36 | -0.07 | 1.58 | 83.2% | 0.653 |
| timesfm25 | 24 | 374 | 5.39 | 6.88 | +0.25 | 1.72 | 85.6% | 0.870 |
| weekly-naive-v1 | 1 | 376 | 6.49 | 8.43 | -0.01 | 3.24 | s.o. | 3.499 |
| weekly-naive-v1 | 3 | 374 | 6.51 | 8.45 | -0.02 | 3.25 | s.o. | 1.775 |
| weekly-naive-v1 | 6 | 374 | 6.52 | 8.45 | -0.01 | 3.26 | s.o. | 1.171 |
| weekly-naive-v1 | 12 | 374 | 6.55 | 8.46 | +0.04 | 3.28 | s.o. | 0.887 |
| weekly-naive-v1 | 24 | 374 | 6.48 | 8.44 | +0.10 | 3.24 | s.o. | 1.046 |
| weekly-naive-v1+conformal80 | 1 | 376 | 6.49 | 8.43 | -0.01 | 2.07 | 81.1% | 3.499 |
| weekly-naive-v1+conformal80 | 3 | 374 | 6.51 | 8.45 | -0.02 | 2.08 | 81.0% | 1.775 |
| weekly-naive-v1+conformal80 | 6 | 374 | 6.52 | 8.45 | -0.01 | 2.08 | 81.0% | 1.171 |
| weekly-naive-v1+conformal80 | 12 | 374 | 6.55 | 8.46 | +0.04 | 2.08 | 81.0% | 0.887 |
| weekly-naive-v1+conformal80 | 24 | 374 | 6.48 | 8.44 | +0.10 | 2.08 | 78.6% | 1.046 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| chronos2 | 1 | persistence-v1 | 376 | 1.82 | 1.85 | 0.982 | [-0.08 ; +0.03] |
| chronos2 | 3 | persistence-v1 | 374 | 3.33 | 3.67 | 0.909 | [-0.52 ; -0.05] |
| chronos2 | 6 | daily-naive-v1 | 374 | 4.42 | 6.44 | 0.686 | [-2.82 ; -0.80] |
| chronos2 | 12 | daily-naive-v1 | 374 | 4.97 | 6.29 | 0.790 | [-2.00 ; -0.54] |
| chronos2 | 24 | daily-naive-v1 | 374 | 5.51 | 6.20 | 0.889 | [-1.37 ; -0.16] |
| timesfm25 | 1 | persistence-v1 | 376 | 1.82 | 1.85 | 0.984 | [-0.07 ; +0.03] |
| timesfm25 | 3 | persistence-v1 | 374 | 3.24 | 3.67 | 0.885 | [-0.59 ; -0.19] |
| timesfm25 | 6 | daily-naive-v1 | 374 | 4.38 | 6.44 | 0.680 | [-2.85 ; -0.79] |
| timesfm25 | 12 | daily-naive-v1 | 374 | 4.83 | 6.29 | 0.767 | [-2.11 ; -0.63] |
| timesfm25 | 24 | daily-naive-v1 | 374 | 5.39 | 6.20 | 0.870 | [-1.29 ; -0.20] |

## 51221364 · patients_waiting

2723 heures, couverture 98.1%, 1872 couples (origine, horizon) appariés en test.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| chronos2 | 1 | 376 | 1.56 | 2.03 | -0.18 | 0.50 | 80.1% | 0.885 |
| chronos2 | 3 | 374 | 2.58 | 3.30 | -0.39 | 0.81 | 74.1% | 0.666 |
| chronos2 | 6 | 374 | 3.01 | 3.75 | -0.52 | 0.93 | 75.1% | 0.494 |
| chronos2 | 12 | 374 | 2.88 | 3.60 | -0.54 | 0.90 | 81.0% | 0.370 |
| chronos2 | 24 | 374 | 2.88 | 3.53 | -0.61 | 0.87 | 82.6% | 0.864 |
| daily-naive-v1 | 1 | 376 | 3.53 | 4.45 | -0.21 | 1.76 | s.o. | 2.005 |
| daily-naive-v1 | 3 | 374 | 3.54 | 4.46 | -0.21 | 1.77 | s.o. | 0.916 |
| daily-naive-v1 | 6 | 374 | 3.54 | 4.46 | -0.18 | 1.77 | s.o. | 0.581 |
| daily-naive-v1 | 12 | 374 | 3.45 | 4.38 | -0.07 | 1.72 | s.o. | 0.443 |
| daily-naive-v1 | 24 | 374 | 3.33 | 4.24 | +0.05 | 1.67 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 376 | 3.53 | 4.45 | -0.21 | 1.07 | 83.5% | 2.005 |
| daily-naive-v1+conformal80 | 3 | 374 | 3.54 | 4.46 | -0.21 | 1.07 | 83.4% | 0.916 |
| daily-naive-v1+conformal80 | 6 | 374 | 3.54 | 4.46 | -0.18 | 1.07 | 83.4% | 0.581 |
| daily-naive-v1+conformal80 | 12 | 374 | 3.45 | 4.38 | -0.07 | 1.05 | 84.8% | 0.443 |
| daily-naive-v1+conformal80 | 24 | 374 | 3.33 | 4.24 | +0.05 | 1.02 | 86.6% | 1.000 |
| persistence-v1 | 1 | 376 | 1.76 | 2.31 | -0.02 | 0.88 | s.o. | 1.000 |
| persistence-v1 | 3 | 374 | 3.87 | 4.76 | -0.04 | 1.93 | s.o. | 1.000 |
| persistence-v1 | 6 | 374 | 6.09 | 7.20 | -0.01 | 3.04 | s.o. | 1.000 |
| persistence-v1 | 12 | 374 | 7.78 | 8.99 | +0.21 | 3.89 | s.o. | 1.000 |
| persistence-v1 | 24 | 374 | 3.33 | 4.24 | +0.05 | 1.67 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 376 | 1.76 | 2.31 | -0.02 | 0.55 | 87.8% | 1.000 |
| persistence-v1+conformal80 | 3 | 374 | 3.87 | 4.76 | -0.04 | 1.15 | 77.3% | 1.000 |
| persistence-v1+conformal80 | 6 | 374 | 6.09 | 7.20 | -0.01 | 1.73 | 76.5% | 1.000 |
| persistence-v1+conformal80 | 12 | 374 | 7.78 | 8.99 | +0.21 | 2.10 | 84.0% | 1.000 |
| persistence-v1+conformal80 | 24 | 374 | 3.33 | 4.24 | +0.05 | 1.02 | 86.6% | 1.000 |
| timesfm25 | 1 | 376 | 1.56 | 2.01 | -0.19 | 0.50 | 82.2% | 0.884 |
| timesfm25 | 3 | 374 | 2.56 | 3.29 | -0.40 | 0.81 | 76.5% | 0.662 |
| timesfm25 | 6 | 374 | 3.01 | 3.71 | -0.54 | 0.91 | 75.9% | 0.494 |
| timesfm25 | 12 | 374 | 2.80 | 3.51 | -0.66 | 0.86 | 82.6% | 0.360 |
| timesfm25 | 24 | 374 | 2.84 | 3.49 | -0.68 | 0.86 | 83.7% | 0.852 |
| weekly-naive-v1 | 1 | 376 | 3.60 | 4.78 | -0.99 | 1.80 | s.o. | 2.047 |
| weekly-naive-v1 | 3 | 374 | 3.61 | 4.79 | -0.98 | 1.81 | s.o. | 0.934 |
| weekly-naive-v1 | 6 | 374 | 3.60 | 4.79 | -0.97 | 1.80 | s.o. | 0.592 |
| weekly-naive-v1 | 12 | 374 | 3.56 | 4.75 | -0.92 | 1.78 | s.o. | 0.457 |
| weekly-naive-v1 | 24 | 374 | 3.60 | 4.81 | -0.95 | 1.80 | s.o. | 1.079 |
| weekly-naive-v1+conformal80 | 1 | 376 | 3.60 | 4.78 | -0.99 | 1.14 | 80.9% | 2.047 |
| weekly-naive-v1+conformal80 | 3 | 374 | 3.61 | 4.79 | -0.98 | 1.14 | 80.7% | 0.934 |
| weekly-naive-v1+conformal80 | 6 | 374 | 3.60 | 4.79 | -0.97 | 1.14 | 80.7% | 0.592 |
| weekly-naive-v1+conformal80 | 12 | 374 | 3.56 | 4.75 | -0.92 | 1.13 | 80.5% | 0.457 |
| weekly-naive-v1+conformal80 | 24 | 374 | 3.60 | 4.81 | -0.95 | 1.14 | 81.3% | 1.079 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| chronos2 | 1 | persistence-v1 | 376 | 1.56 | 1.76 | 0.885 | [-0.26 ; -0.12] |
| chronos2 | 3 | persistence-v1 | 374 | 2.58 | 3.87 | 0.666 | [-1.51 ; -1.05] |
| chronos2 | 6 | daily-naive-v1 | 374 | 3.01 | 3.54 | 0.851 | [-0.89 ; -0.17] |
| chronos2 | 12 | daily-naive-v1 | 374 | 2.88 | 3.45 | 0.836 | [-0.91 ; -0.21] |
| chronos2 | 24 | daily-naive-v1 | 374 | 2.88 | 3.33 | 0.864 | [-0.78 ; -0.19] |
| timesfm25 | 1 | persistence-v1 | 376 | 1.56 | 1.76 | 0.884 | [-0.25 ; -0.13] |
| timesfm25 | 3 | persistence-v1 | 374 | 2.56 | 3.87 | 0.662 | [-1.53 ; -1.04] |
| timesfm25 | 6 | daily-naive-v1 | 374 | 3.01 | 3.54 | 0.851 | [-0.87 ; -0.15] |
| timesfm25 | 12 | daily-naive-v1 | 374 | 2.80 | 3.45 | 0.812 | [-0.99 ; -0.28] |
| timesfm25 | 24 | daily-naive-v1 | 374 | 2.84 | 3.33 | 0.852 | [-0.83 ; -0.22] |
