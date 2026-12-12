# Backtest rolling-origin : boussole_archive_e63d96a438fb7eb1.csv (boussole) + github_archive_ef1d703a332a4277.csv (github)

Disponibilité : **reconstructed**. Généré le 2026-12-12T22:18:59.488654+00:00. Résultats rétrospectifs : ils ne valident aucune prévision prospective.

Archives réunies heure par heure : 51218394 (1490 heures en double, 0 conflit(s)), 51224541 (1490 heures en double, 0 conflit(s)), 51221364 (1490 heures en double, 0 conflit(s)).

- chronos2 : amazon/chronos-2 à la révision `29ec3766d36d`, chronos-forecasting 2.3.2, cuda, chargement 7.7 s, 0.9 ms par fenêtre sur 7420 fenêtres, poids 456 Mo en mémoire GPU, pic de calcul 185 Mo.
- timesfm25 : google/timesfm-2.5-200m-pytorch à la révision `1d952420fba8`, timesfm 2.0.2, cuda, chargement 4.2 s, 3.3 ms par fenêtre sur 7420 fenêtres, poids 882 Mo en mémoire GPU, pic de calcul 72 Mo.

## 51218394 · occupancy_pct

2723 heures, couverture 97.7%, 885 couples (origine, horizon) appariés en test.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| chronos2 | 1 | 177 | 4.61 | 6.10 | -0.36 | 1.51 | 80.8% | 1.013 |
| chronos2 | 3 | 177 | 9.24 | 11.40 | -0.69 | 2.88 | 68.9% | 0.959 |
| chronos2 | 6 | 177 | 12.66 | 15.57 | -1.17 | 3.95 | 64.4% | 0.876 |
| chronos2 | 12 | 177 | 15.60 | 19.01 | -2.17 | 4.93 | 64.4% | 0.782 |
| chronos2 | 24 | 177 | 15.15 | 19.04 | -4.18 | 4.99 | 71.8% | 0.868 |
| daily-naive-v1 | 1 | 177 | 17.36 | 22.41 | -0.45 | 8.68 | s.o. | 3.816 |
| daily-naive-v1 | 3 | 177 | 17.60 | 22.65 | -0.69 | 8.80 | s.o. | 1.825 |
| daily-naive-v1 | 6 | 177 | 17.47 | 22.49 | -0.56 | 8.73 | s.o. | 1.209 |
| daily-naive-v1 | 12 | 177 | 17.45 | 22.48 | -0.54 | 8.72 | s.o. | 0.874 |
| daily-naive-v1 | 24 | 177 | 17.46 | 22.46 | -0.50 | 8.73 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 177 | 17.36 | 22.41 | -0.45 | 5.61 | 76.8% | 3.816 |
| daily-naive-v1+conformal80 | 3 | 177 | 17.60 | 22.65 | -0.69 | 5.67 | 75.7% | 1.825 |
| daily-naive-v1+conformal80 | 6 | 177 | 17.47 | 22.49 | -0.56 | 5.63 | 77.4% | 1.209 |
| daily-naive-v1+conformal80 | 12 | 177 | 17.45 | 22.48 | -0.54 | 5.64 | 77.4% | 0.874 |
| daily-naive-v1+conformal80 | 24 | 177 | 17.46 | 22.46 | -0.50 | 5.67 | 75.7% | 1.000 |
| persistence-v1 | 1 | 177 | 4.55 | 6.11 | -0.02 | 2.27 | s.o. | 1.000 |
| persistence-v1 | 3 | 177 | 9.64 | 12.07 | +0.22 | 4.82 | s.o. | 1.000 |
| persistence-v1 | 6 | 177 | 14.45 | 17.67 | +0.53 | 7.23 | s.o. | 1.000 |
| persistence-v1 | 12 | 177 | 19.96 | 24.51 | +0.53 | 9.98 | s.o. | 1.000 |
| persistence-v1 | 24 | 177 | 17.46 | 22.46 | -0.50 | 8.73 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 177 | 4.55 | 6.11 | -0.02 | 1.48 | 81.9% | 1.000 |
| persistence-v1+conformal80 | 3 | 177 | 9.64 | 12.07 | +0.22 | 3.08 | 72.3% | 1.000 |
| persistence-v1+conformal80 | 6 | 177 | 14.45 | 17.67 | +0.53 | 4.56 | 67.2% | 1.000 |
| persistence-v1+conformal80 | 12 | 177 | 19.96 | 24.51 | +0.53 | 6.28 | 63.3% | 1.000 |
| persistence-v1+conformal80 | 24 | 177 | 17.46 | 22.46 | -0.50 | 5.67 | 75.7% | 1.000 |
| timesfm25 | 1 | 177 | 4.38 | 5.87 | -0.15 | 1.48 | 86.4% | 0.963 |
| timesfm25 | 3 | 177 | 8.37 | 10.56 | -0.20 | 2.67 | 72.9% | 0.868 |
| timesfm25 | 6 | 177 | 11.52 | 14.03 | -0.42 | 3.54 | 68.4% | 0.797 |
| timesfm25 | 12 | 177 | 14.56 | 17.95 | -0.86 | 4.59 | 68.9% | 0.729 |
| timesfm25 | 24 | 177 | 14.18 | 17.96 | -1.78 | 4.68 | 73.4% | 0.812 |
| weekly-naive-v1 | 1 | 177 | 16.05 | 20.06 | +0.53 | 8.02 | s.o. | 3.528 |
| weekly-naive-v1 | 3 | 177 | 16.02 | 20.06 | +0.50 | 8.01 | s.o. | 1.661 |
| weekly-naive-v1 | 6 | 177 | 16.19 | 20.14 | +0.19 | 8.09 | s.o. | 1.120 |
| weekly-naive-v1 | 12 | 177 | 16.24 | 20.15 | -0.62 | 8.12 | s.o. | 0.814 |
| weekly-naive-v1 | 24 | 177 | 15.87 | 19.73 | -1.27 | 7.94 | s.o. | 0.909 |
| weekly-naive-v1+conformal80 | 1 | 177 | 16.05 | 20.06 | +0.53 | 5.15 | 75.1% | 3.528 |
| weekly-naive-v1+conformal80 | 3 | 177 | 16.02 | 20.06 | +0.50 | 5.15 | 75.1% | 1.661 |
| weekly-naive-v1+conformal80 | 6 | 177 | 16.19 | 20.14 | +0.19 | 5.18 | 75.1% | 1.120 |
| weekly-naive-v1+conformal80 | 12 | 177 | 16.24 | 20.15 | -0.62 | 5.18 | 75.7% | 0.814 |
| weekly-naive-v1+conformal80 | 24 | 177 | 15.87 | 19.73 | -1.27 | 4.98 | 79.1% | 0.909 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| chronos2 | 1 | persistence-v1 | 177 | 4.61 | 4.55 | 1.013 | [-0.30 ; +0.55] |
| chronos2 | 3 | persistence-v1 | 177 | 9.24 | 9.64 | 0.959 | [-1.25 ; +1.39] |
| chronos2 | 6 | persistence-v1 | 177 | 12.66 | 14.45 | 0.876 | [-3.62 ; +1.70] |
| chronos2 | 12 | daily-naive-v1 | 177 | 15.60 | 17.45 | 0.894 | [-4.41 ; +1.03] |
| chronos2 | 24 | daily-naive-v1 | 177 | 15.15 | 17.46 | 0.868 | [-5.18 ; -0.29] |
| timesfm25 | 1 | persistence-v1 | 177 | 4.38 | 4.55 | 0.963 | [-0.50 ; +0.26] |
| timesfm25 | 3 | persistence-v1 | 177 | 8.37 | 9.64 | 0.868 | [-1.95 ; +0.23] |
| timesfm25 | 6 | persistence-v1 | 177 | 11.52 | 14.45 | 0.797 | [-4.47 ; +0.48] |
| timesfm25 | 12 | daily-naive-v1 | 177 | 14.56 | 17.45 | 0.834 | [-5.79 ; -0.07] |
| timesfm25 | 24 | daily-naive-v1 | 177 | 14.18 | 17.46 | 0.812 | [-5.84 ; -1.58] |

## 51224541 · occupancy_pct

2723 heures, couverture 98.1%, 1872 couples (origine, horizon) appariés en test.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| chronos2 | 1 | 376 | 7.54 | 9.55 | -0.00 | 2.39 | 79.0% | 1.036 |
| chronos2 | 3 | 374 | 13.69 | 17.13 | -0.11 | 4.22 | 78.9% | 0.978 |
| chronos2 | 6 | 374 | 17.10 | 21.23 | -0.49 | 5.26 | 78.3% | 0.906 |
| chronos2 | 12 | 374 | 19.37 | 23.58 | -0.67 | 5.86 | 78.6% | 0.907 |
| chronos2 | 24 | 374 | 20.41 | 24.74 | -1.00 | 6.22 | 81.6% | 0.886 |
| daily-naive-v1 | 1 | 376 | 22.82 | 28.64 | -1.45 | 11.41 | s.o. | 3.137 |
| daily-naive-v1 | 3 | 374 | 22.66 | 28.44 | -1.17 | 11.33 | s.o. | 1.619 |
| daily-naive-v1 | 6 | 374 | 22.39 | 28.18 | -0.77 | 11.20 | s.o. | 1.186 |
| daily-naive-v1 | 12 | 374 | 22.53 | 28.33 | +0.27 | 11.26 | s.o. | 1.055 |
| daily-naive-v1 | 24 | 374 | 23.04 | 28.89 | +1.39 | 11.52 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 376 | 22.82 | 28.64 | -1.45 | 7.14 | 76.6% | 3.137 |
| daily-naive-v1+conformal80 | 3 | 374 | 22.66 | 28.44 | -1.17 | 7.09 | 77.0% | 1.619 |
| daily-naive-v1+conformal80 | 6 | 374 | 22.39 | 28.18 | -0.77 | 7.03 | 77.5% | 1.186 |
| daily-naive-v1+conformal80 | 12 | 374 | 22.53 | 28.33 | +0.27 | 7.08 | 77.0% | 1.055 |
| daily-naive-v1+conformal80 | 24 | 374 | 23.04 | 28.89 | +1.39 | 7.24 | 75.4% | 1.000 |
| persistence-v1 | 1 | 376 | 7.28 | 9.64 | +0.03 | 3.64 | s.o. | 1.000 |
| persistence-v1 | 3 | 374 | 14.00 | 17.75 | +0.13 | 7.00 | s.o. | 1.000 |
| persistence-v1 | 6 | 374 | 18.88 | 23.77 | +0.39 | 9.44 | s.o. | 1.000 |
| persistence-v1 | 12 | 374 | 21.36 | 27.34 | +0.54 | 10.68 | s.o. | 1.000 |
| persistence-v1 | 24 | 374 | 23.04 | 28.89 | +1.39 | 11.52 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 376 | 7.28 | 9.64 | +0.03 | 2.43 | 73.1% | 1.000 |
| persistence-v1+conformal80 | 3 | 374 | 14.00 | 17.75 | +0.13 | 4.44 | 74.1% | 1.000 |
| persistence-v1+conformal80 | 6 | 374 | 18.88 | 23.77 | +0.39 | 5.93 | 79.1% | 1.000 |
| persistence-v1+conformal80 | 12 | 374 | 21.36 | 27.34 | +0.54 | 6.80 | 75.9% | 1.000 |
| persistence-v1+conformal80 | 24 | 374 | 23.04 | 28.89 | +1.39 | 7.24 | 75.4% | 1.000 |
| timesfm25 | 1 | 376 | 7.43 | 9.41 | -0.11 | 2.39 | 84.6% | 1.021 |
| timesfm25 | 3 | 374 | 13.30 | 16.69 | +0.13 | 4.15 | 77.3% | 0.950 |
| timesfm25 | 6 | 374 | 16.49 | 20.54 | +0.39 | 5.12 | 80.2% | 0.873 |
| timesfm25 | 12 | 374 | 18.08 | 22.07 | +1.12 | 5.55 | 82.9% | 0.847 |
| timesfm25 | 24 | 374 | 19.60 | 23.74 | +1.40 | 5.98 | 80.5% | 0.851 |
| weekly-naive-v1 | 1 | 376 | 21.34 | 26.22 | -3.19 | 10.67 | s.o. | 2.933 |
| weekly-naive-v1 | 3 | 374 | 21.44 | 26.29 | -3.22 | 10.72 | s.o. | 1.531 |
| weekly-naive-v1 | 6 | 374 | 21.57 | 26.37 | -3.49 | 10.79 | s.o. | 1.143 |
| weekly-naive-v1 | 12 | 374 | 21.36 | 26.18 | -3.04 | 10.68 | s.o. | 1.000 |
| weekly-naive-v1 | 24 | 374 | 21.24 | 26.09 | -2.02 | 10.62 | s.o. | 0.922 |
| weekly-naive-v1+conformal80 | 1 | 376 | 21.34 | 26.22 | -3.19 | 6.63 | 75.3% | 2.933 |
| weekly-naive-v1+conformal80 | 3 | 374 | 21.44 | 26.29 | -3.22 | 6.65 | 75.1% | 1.531 |
| weekly-naive-v1+conformal80 | 6 | 374 | 21.57 | 26.37 | -3.49 | 6.67 | 75.1% | 1.143 |
| weekly-naive-v1+conformal80 | 12 | 374 | 21.36 | 26.18 | -3.04 | 6.62 | 75.7% | 1.000 |
| weekly-naive-v1+conformal80 | 24 | 374 | 21.24 | 26.09 | -2.02 | 6.60 | 75.7% | 0.922 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| chronos2 | 1 | persistence-v1 | 376 | 7.54 | 7.28 | 1.036 | [+0.05 ; +0.53] |
| chronos2 | 3 | persistence-v1 | 374 | 13.69 | 14.00 | 0.978 | [-0.78 ; +0.30] |
| chronos2 | 6 | persistence-v1 | 374 | 17.10 | 18.88 | 0.906 | [-2.83 ; -0.42] |
| chronos2 | 12 | persistence-v1 | 374 | 19.37 | 21.36 | 0.907 | [-4.06 ; -0.18] |
| chronos2 | 24 | weekly-naive-v1 | 374 | 20.41 | 21.24 | 0.961 | [-4.23 ; +1.94] |
| timesfm25 | 1 | persistence-v1 | 376 | 7.43 | 7.28 | 1.021 | [-0.11 ; +0.41] |
| timesfm25 | 3 | persistence-v1 | 374 | 13.30 | 14.00 | 0.950 | [-1.31 ; -0.06] |
| timesfm25 | 6 | persistence-v1 | 374 | 16.49 | 18.88 | 0.873 | [-3.65 ; -0.89] |
| timesfm25 | 12 | persistence-v1 | 374 | 18.08 | 21.36 | 0.847 | [-5.24 ; -1.25] |
| timesfm25 | 24 | weekly-naive-v1 | 374 | 19.60 | 21.24 | 0.923 | [-4.84 ; +1.22] |

## 51221364 · occupancy_pct

2723 heures, couverture 98.1%, 1872 couples (origine, horizon) appariés en test.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| chronos2 | 1 | 376 | 12.34 | 15.97 | -0.32 | 4.02 | 71.5% | 1.112 |
| chronos2 | 3 | 374 | 20.64 | 26.29 | -1.42 | 6.56 | 75.1% | 0.995 |
| chronos2 | 6 | 374 | 24.19 | 31.06 | -2.34 | 7.79 | 76.5% | 0.938 |
| chronos2 | 12 | 374 | 27.34 | 32.93 | -2.55 | 8.43 | 74.6% | 0.850 |
| chronos2 | 24 | 374 | 27.08 | 33.33 | -3.52 | 8.44 | 79.9% | 0.851 |
| daily-naive-v1 | 1 | 376 | 31.24 | 38.77 | -0.95 | 15.62 | s.o. | 2.817 |
| daily-naive-v1 | 3 | 374 | 31.26 | 38.81 | -0.80 | 15.63 | s.o. | 1.507 |
| daily-naive-v1 | 6 | 374 | 31.03 | 38.54 | -0.58 | 15.52 | s.o. | 1.204 |
| daily-naive-v1 | 12 | 374 | 31.80 | 39.38 | -1.57 | 15.90 | s.o. | 0.988 |
| daily-naive-v1 | 24 | 374 | 31.84 | 39.48 | -2.38 | 15.92 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 376 | 31.24 | 38.77 | -0.95 | 9.52 | 88.6% | 2.817 |
| daily-naive-v1+conformal80 | 3 | 374 | 31.26 | 38.81 | -0.80 | 9.53 | 88.5% | 1.507 |
| daily-naive-v1+conformal80 | 6 | 374 | 31.03 | 38.54 | -0.58 | 9.49 | 88.8% | 1.204 |
| daily-naive-v1+conformal80 | 12 | 374 | 31.80 | 39.38 | -1.57 | 9.68 | 88.2% | 0.988 |
| daily-naive-v1+conformal80 | 24 | 374 | 31.84 | 39.48 | -2.38 | 9.68 | 88.2% | 1.000 |
| persistence-v1 | 1 | 376 | 11.09 | 15.90 | -0.08 | 5.55 | s.o. | 1.000 |
| persistence-v1 | 3 | 374 | 20.74 | 27.20 | -0.27 | 10.37 | s.o. | 1.000 |
| persistence-v1 | 6 | 374 | 25.77 | 34.31 | -0.42 | 12.89 | s.o. | 1.000 |
| persistence-v1 | 12 | 374 | 32.17 | 38.80 | -0.66 | 16.09 | s.o. | 1.000 |
| persistence-v1 | 24 | 374 | 31.84 | 39.48 | -2.38 | 15.92 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 376 | 11.09 | 15.90 | -0.08 | 3.72 | 84.3% | 1.000 |
| persistence-v1+conformal80 | 3 | 374 | 20.74 | 27.20 | -0.27 | 6.68 | 81.6% | 1.000 |
| persistence-v1+conformal80 | 6 | 374 | 25.77 | 34.31 | -0.42 | 8.21 | 87.7% | 1.000 |
| persistence-v1+conformal80 | 12 | 374 | 32.17 | 38.80 | -0.66 | 9.53 | 89.8% | 1.000 |
| persistence-v1+conformal80 | 24 | 374 | 31.84 | 39.48 | -2.38 | 9.68 | 88.2% | 1.000 |
| timesfm25 | 1 | 376 | 12.12 | 15.76 | -0.32 | 3.90 | 82.7% | 1.092 |
| timesfm25 | 3 | 374 | 20.25 | 25.24 | -0.65 | 6.34 | 73.5% | 0.976 |
| timesfm25 | 6 | 374 | 23.44 | 29.35 | -1.31 | 7.36 | 76.2% | 0.909 |
| timesfm25 | 12 | 374 | 26.06 | 31.29 | -2.48 | 7.92 | 78.1% | 0.810 |
| timesfm25 | 24 | 374 | 25.73 | 31.54 | -4.90 | 7.94 | 79.9% | 0.808 |
| weekly-naive-v1 | 1 | 376 | 34.45 | 44.00 | -2.87 | 17.23 | s.o. | 3.106 |
| weekly-naive-v1 | 3 | 374 | 34.45 | 44.01 | -2.70 | 17.22 | s.o. | 1.661 |
| weekly-naive-v1 | 6 | 374 | 34.71 | 44.23 | -2.96 | 17.36 | s.o. | 1.347 |
| weekly-naive-v1 | 12 | 374 | 34.90 | 44.47 | -4.60 | 17.45 | s.o. | 1.085 |
| weekly-naive-v1 | 24 | 374 | 34.90 | 44.63 | -6.91 | 17.45 | s.o. | 1.096 |
| weekly-naive-v1+conformal80 | 1 | 376 | 34.45 | 44.00 | -2.87 | 10.92 | 78.5% | 3.106 |
| weekly-naive-v1+conformal80 | 3 | 374 | 34.45 | 44.01 | -2.70 | 10.92 | 78.6% | 1.661 |
| weekly-naive-v1+conformal80 | 6 | 374 | 34.71 | 44.23 | -2.96 | 11.00 | 77.8% | 1.347 |
| weekly-naive-v1+conformal80 | 12 | 374 | 34.90 | 44.47 | -4.60 | 11.10 | 77.3% | 1.085 |
| weekly-naive-v1+conformal80 | 24 | 374 | 34.90 | 44.63 | -6.91 | 11.16 | 77.0% | 1.096 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| chronos2 | 1 | persistence-v1 | 376 | 12.34 | 11.09 | 1.112 | [+0.92 ; +1.50] |
| chronos2 | 3 | persistence-v1 | 374 | 20.64 | 20.74 | 0.995 | [-0.96 ; +0.91] |
| chronos2 | 6 | persistence-v1 | 374 | 24.19 | 25.77 | 0.938 | [-2.94 ; +0.36] |
| chronos2 | 12 | persistence-v1 | 374 | 27.34 | 32.17 | 0.850 | [-7.68 ; -2.29] |
| chronos2 | 24 | weekly-naive-v1 | 374 | 27.08 | 34.90 | 0.776 | [-13.32 ; -1.89] |
| timesfm25 | 1 | persistence-v1 | 376 | 12.12 | 11.09 | 1.092 | [+0.61 ; +1.32] |
| timesfm25 | 3 | persistence-v1 | 374 | 20.25 | 20.74 | 0.976 | [-1.55 ; +0.52] |
| timesfm25 | 6 | persistence-v1 | 374 | 23.44 | 25.77 | 0.909 | [-3.94 ; -0.38] |
| timesfm25 | 12 | persistence-v1 | 374 | 26.06 | 32.17 | 0.810 | [-8.77 ; -3.94] |
| timesfm25 | 24 | weekly-naive-v1 | 374 | 25.73 | 34.90 | 0.737 | [-14.18 ; -4.13] |
