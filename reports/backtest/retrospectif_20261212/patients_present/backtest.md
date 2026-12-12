# Backtest rolling-origin : boussole_archive_e63d96a438fb7eb1.csv (boussole) + github_archive_ef1d703a332a4277.csv (github)

Disponibilité : **reconstructed**. Généré le 2026-12-12T22:18:08.011428+00:00. Résultats rétrospectifs : ils ne valident aucune prévision prospective.

Archives réunies heure par heure : 51218394 (1490 heures en double, 0 conflit(s)), 51224541 (1490 heures en double, 0 conflit(s)), 51221364 (1490 heures en double, 0 conflit(s)).

- chronos2 : amazon/chronos-2 à la révision `29ec3766d36d`, chronos-forecasting 2.3.2, cuda, chargement 7.8 s, 0.8 ms par fenêtre sur 7420 fenêtres, poids 456 Mo en mémoire GPU, pic de calcul 185 Mo.
- timesfm25 : google/timesfm-2.5-200m-pytorch à la révision `1d952420fba8`, timesfm 2.0.2, cuda, chargement 4.1 s, 3.3 ms par fenêtre sur 7420 fenêtres, poids 882 Mo en mémoire GPU, pic de calcul 72 Mo.

## 51218394 · patients_present

2723 heures, couverture 97.7%, 885 couples (origine, horizon) appariés en test.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| chronos2 | 1 | 177 | 2.92 | 3.76 | -0.18 | 0.94 | 85.3% | 0.838 |
| chronos2 | 3 | 177 | 5.93 | 7.42 | -0.15 | 1.86 | 76.3% | 0.707 |
| chronos2 | 6 | 177 | 7.80 | 9.84 | -0.32 | 2.45 | 73.4% | 0.560 |
| chronos2 | 12 | 177 | 9.91 | 12.39 | -0.55 | 3.08 | 74.0% | 0.491 |
| chronos2 | 24 | 177 | 10.17 | 12.45 | -1.38 | 3.09 | 70.6% | 0.829 |
| daily-naive-v1 | 1 | 177 | 12.59 | 15.51 | +1.15 | 6.29 | s.o. | 3.611 |
| daily-naive-v1 | 3 | 177 | 12.69 | 15.63 | +1.05 | 6.34 | s.o. | 1.512 |
| daily-naive-v1 | 6 | 177 | 12.84 | 15.71 | +0.88 | 6.42 | s.o. | 0.921 |
| daily-naive-v1 | 12 | 177 | 12.70 | 15.64 | +0.42 | 6.35 | s.o. | 0.629 |
| daily-naive-v1 | 24 | 177 | 12.27 | 15.36 | -0.39 | 6.13 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 177 | 12.59 | 15.51 | +1.15 | 3.96 | 70.6% | 3.611 |
| daily-naive-v1+conformal80 | 3 | 177 | 12.69 | 15.63 | +1.05 | 4.02 | 67.8% | 1.512 |
| daily-naive-v1+conformal80 | 6 | 177 | 12.84 | 15.71 | +0.88 | 4.05 | 67.2% | 0.921 |
| daily-naive-v1+conformal80 | 12 | 177 | 12.70 | 15.64 | +0.42 | 4.03 | 67.2% | 0.629 |
| daily-naive-v1+conformal80 | 24 | 177 | 12.27 | 15.36 | -0.39 | 3.99 | 67.8% | 1.000 |
| persistence-v1 | 1 | 177 | 3.49 | 4.59 | -0.04 | 1.74 | s.o. | 1.000 |
| persistence-v1 | 3 | 177 | 8.39 | 10.62 | +0.19 | 4.19 | s.o. | 1.000 |
| persistence-v1 | 6 | 177 | 13.94 | 16.83 | +0.56 | 6.97 | s.o. | 1.000 |
| persistence-v1 | 12 | 177 | 20.20 | 23.41 | +1.14 | 10.10 | s.o. | 1.000 |
| persistence-v1 | 24 | 177 | 12.27 | 15.36 | -0.39 | 6.13 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 177 | 3.49 | 4.59 | -0.04 | 1.13 | 84.7% | 1.000 |
| persistence-v1+conformal80 | 3 | 177 | 8.39 | 10.62 | +0.19 | 2.64 | 75.1% | 1.000 |
| persistence-v1+conformal80 | 6 | 177 | 13.94 | 16.83 | +0.56 | 4.24 | 75.7% | 1.000 |
| persistence-v1+conformal80 | 12 | 177 | 20.20 | 23.41 | +1.14 | 5.94 | 70.1% | 1.000 |
| persistence-v1+conformal80 | 24 | 177 | 12.27 | 15.36 | -0.39 | 3.99 | 67.8% | 1.000 |
| timesfm25 | 1 | 177 | 2.90 | 3.76 | -0.09 | 0.93 | 92.7% | 0.831 |
| timesfm25 | 3 | 177 | 5.72 | 7.31 | +0.22 | 1.80 | 81.4% | 0.681 |
| timesfm25 | 6 | 177 | 7.57 | 9.66 | +0.48 | 2.40 | 81.9% | 0.543 |
| timesfm25 | 12 | 177 | 9.25 | 11.49 | +0.55 | 2.84 | 80.8% | 0.458 |
| timesfm25 | 24 | 177 | 9.20 | 11.22 | -0.12 | 2.79 | 82.5% | 0.750 |
| weekly-naive-v1 | 1 | 177 | 8.86 | 11.32 | +1.73 | 4.43 | s.o. | 2.543 |
| weekly-naive-v1 | 3 | 177 | 8.80 | 11.30 | +1.80 | 4.40 | s.o. | 1.049 |
| weekly-naive-v1 | 6 | 177 | 8.75 | 11.27 | +1.85 | 4.38 | s.o. | 0.628 |
| weekly-naive-v1 | 12 | 177 | 8.77 | 11.29 | +1.72 | 4.38 | s.o. | 0.434 |
| weekly-naive-v1 | 24 | 177 | 8.85 | 11.34 | +1.33 | 4.43 | s.o. | 0.722 |
| weekly-naive-v1+conformal80 | 1 | 177 | 8.86 | 11.32 | +1.73 | 2.83 | 79.7% | 2.543 |
| weekly-naive-v1+conformal80 | 3 | 177 | 8.80 | 11.30 | +1.80 | 2.82 | 79.7% | 1.049 |
| weekly-naive-v1+conformal80 | 6 | 177 | 8.75 | 11.27 | +1.85 | 2.82 | 79.7% | 0.628 |
| weekly-naive-v1+conformal80 | 12 | 177 | 8.77 | 11.29 | +1.72 | 2.82 | 79.7% | 0.434 |
| weekly-naive-v1+conformal80 | 24 | 177 | 8.85 | 11.34 | +1.33 | 2.82 | 76.8% | 0.722 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| chronos2 | 1 | persistence-v1 | 177 | 2.92 | 3.49 | 0.838 | [-0.82 ; -0.34] |
| chronos2 | 3 | persistence-v1 | 177 | 5.93 | 8.39 | 0.707 | [-3.29 ; -1.38] |
| chronos2 | 6 | weekly-naive-v1 | 177 | 7.80 | 8.75 | 0.892 | [-3.39 ; +0.67] |
| chronos2 | 12 | weekly-naive-v1 | 177 | 9.91 | 8.77 | 1.130 | [-1.66 ; +3.69] |
| chronos2 | 24 | daily-naive-v1 | 177 | 10.17 | 12.27 | 0.829 | [-4.05 ; -1.36] |
| timesfm25 | 1 | persistence-v1 | 177 | 2.90 | 3.49 | 0.831 | [-0.82 ; -0.34] |
| timesfm25 | 3 | persistence-v1 | 177 | 5.72 | 8.39 | 0.681 | [-3.49 ; -1.52] |
| timesfm25 | 6 | weekly-naive-v1 | 177 | 7.57 | 8.75 | 0.865 | [-3.28 ; +0.31] |
| timesfm25 | 12 | weekly-naive-v1 | 177 | 9.25 | 8.77 | 1.054 | [-2.11 ; +2.90] |
| timesfm25 | 24 | daily-naive-v1 | 177 | 9.20 | 12.27 | 0.750 | [-5.12 ; -2.29] |

## 51224541 · patients_present

2723 heures, couverture 98.1%, 1872 couples (origine, horizon) appariés en test.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| chronos2 | 1 | 376 | 2.23 | 2.86 | -0.12 | 0.71 | 80.6% | 1.015 |
| chronos2 | 3 | 374 | 3.83 | 5.01 | -0.40 | 1.23 | 79.4% | 0.882 |
| chronos2 | 6 | 374 | 5.26 | 6.93 | -0.85 | 1.72 | 77.8% | 0.784 |
| chronos2 | 12 | 374 | 5.76 | 7.78 | -1.11 | 1.93 | 80.7% | 0.682 |
| chronos2 | 24 | 374 | 6.50 | 8.67 | -1.41 | 2.17 | 81.6% | 0.887 |
| daily-naive-v1 | 1 | 376 | 7.61 | 10.18 | -0.84 | 3.81 | s.o. | 3.462 |
| daily-naive-v1 | 3 | 374 | 7.55 | 10.10 | -0.74 | 3.78 | s.o. | 1.739 |
| daily-naive-v1 | 6 | 374 | 7.46 | 10.02 | -0.59 | 3.73 | s.o. | 1.111 |
| daily-naive-v1 | 12 | 374 | 7.21 | 9.63 | -0.10 | 3.60 | s.o. | 0.853 |
| daily-naive-v1 | 24 | 374 | 7.33 | 9.77 | +0.71 | 3.66 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 376 | 7.61 | 10.18 | -0.84 | 2.58 | 75.5% | 3.462 |
| daily-naive-v1+conformal80 | 3 | 374 | 7.55 | 10.10 | -0.74 | 2.56 | 75.9% | 1.739 |
| daily-naive-v1+conformal80 | 6 | 374 | 7.46 | 10.02 | -0.59 | 2.52 | 76.7% | 1.111 |
| daily-naive-v1+conformal80 | 12 | 374 | 7.21 | 9.63 | -0.10 | 2.39 | 79.1% | 0.853 |
| daily-naive-v1+conformal80 | 24 | 374 | 7.33 | 9.77 | +0.71 | 2.42 | 78.9% | 1.000 |
| persistence-v1 | 1 | 376 | 2.20 | 2.94 | -0.01 | 1.10 | s.o. | 1.000 |
| persistence-v1 | 3 | 374 | 4.34 | 5.58 | -0.03 | 2.17 | s.o. | 1.000 |
| persistence-v1 | 6 | 374 | 6.72 | 8.61 | +0.05 | 3.36 | s.o. | 1.000 |
| persistence-v1 | 12 | 374 | 8.45 | 11.09 | +0.37 | 4.22 | s.o. | 1.000 |
| persistence-v1 | 24 | 374 | 7.33 | 9.77 | +0.71 | 3.66 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 376 | 2.20 | 2.94 | -0.01 | 0.72 | 88.6% | 1.000 |
| persistence-v1+conformal80 | 3 | 374 | 4.34 | 5.58 | -0.03 | 1.38 | 88.5% | 1.000 |
| persistence-v1+conformal80 | 6 | 374 | 6.72 | 8.61 | +0.05 | 2.14 | 83.2% | 1.000 |
| persistence-v1+conformal80 | 12 | 374 | 8.45 | 11.09 | +0.37 | 2.76 | 86.6% | 1.000 |
| persistence-v1+conformal80 | 24 | 374 | 7.33 | 9.77 | +0.71 | 2.42 | 78.9% | 1.000 |
| timesfm25 | 1 | 376 | 2.17 | 2.84 | +0.01 | 0.71 | 85.6% | 0.985 |
| timesfm25 | 3 | 374 | 3.85 | 4.95 | -0.15 | 1.22 | 82.1% | 0.886 |
| timesfm25 | 6 | 374 | 5.19 | 6.83 | -0.21 | 1.69 | 80.7% | 0.772 |
| timesfm25 | 12 | 374 | 5.68 | 7.50 | -0.05 | 1.89 | 86.6% | 0.673 |
| timesfm25 | 24 | 374 | 6.24 | 8.26 | +0.50 | 2.07 | 86.6% | 0.851 |
| weekly-naive-v1 | 1 | 376 | 7.05 | 9.64 | +0.30 | 3.53 | s.o. | 3.207 |
| weekly-naive-v1 | 3 | 374 | 7.08 | 9.66 | +0.32 | 3.54 | s.o. | 1.631 |
| weekly-naive-v1 | 6 | 374 | 7.02 | 9.63 | +0.24 | 3.51 | s.o. | 1.045 |
| weekly-naive-v1 | 12 | 374 | 7.03 | 9.63 | +0.22 | 3.51 | s.o. | 0.832 |
| weekly-naive-v1 | 24 | 374 | 6.98 | 9.61 | +0.29 | 3.49 | s.o. | 0.953 |
| weekly-naive-v1+conformal80 | 1 | 376 | 7.05 | 9.64 | +0.30 | 2.37 | 79.0% | 3.207 |
| weekly-naive-v1+conformal80 | 3 | 374 | 7.08 | 9.66 | +0.32 | 2.38 | 78.9% | 1.631 |
| weekly-naive-v1+conformal80 | 6 | 374 | 7.02 | 9.63 | +0.24 | 2.37 | 78.9% | 1.045 |
| weekly-naive-v1+conformal80 | 12 | 374 | 7.03 | 9.63 | +0.22 | 2.38 | 77.3% | 0.832 |
| weekly-naive-v1+conformal80 | 24 | 374 | 6.98 | 9.61 | +0.29 | 2.36 | 78.9% | 0.953 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| chronos2 | 1 | persistence-v1 | 376 | 2.23 | 2.20 | 1.015 | [-0.05 ; +0.18] |
| chronos2 | 3 | persistence-v1 | 374 | 3.83 | 4.34 | 0.882 | [-0.82 ; -0.03] |
| chronos2 | 6 | daily-naive-v1 | 374 | 5.26 | 7.46 | 0.705 | [-3.23 ; -0.78] |
| chronos2 | 12 | daily-naive-v1 | 374 | 5.76 | 7.21 | 0.799 | [-2.48 ; -0.41] |
| chronos2 | 24 | daily-naive-v1 | 374 | 6.50 | 7.33 | 0.887 | [-1.62 ; -0.03] |
| timesfm25 | 1 | persistence-v1 | 376 | 2.17 | 2.20 | 0.985 | [-0.06 ; +0.02] |
| timesfm25 | 3 | persistence-v1 | 374 | 3.85 | 4.34 | 0.886 | [-0.71 ; -0.20] |
| timesfm25 | 6 | daily-naive-v1 | 374 | 5.19 | 7.46 | 0.695 | [-3.45 ; -0.76] |
| timesfm25 | 12 | daily-naive-v1 | 374 | 5.68 | 7.21 | 0.789 | [-2.70 ; -0.41] |
| timesfm25 | 24 | daily-naive-v1 | 374 | 6.24 | 7.33 | 0.851 | [-1.78 ; -0.31] |

## 51221364 · patients_present

2723 heures, couverture 98.1%, 1872 couples (origine, horizon) appariés en test.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| chronos2 | 1 | 376 | 1.93 | 2.47 | -0.18 | 0.62 | 79.0% | 0.920 |
| chronos2 | 3 | 374 | 3.02 | 3.92 | -0.30 | 0.98 | 73.8% | 0.689 |
| chronos2 | 6 | 374 | 3.51 | 4.48 | -0.39 | 1.11 | 75.1% | 0.510 |
| chronos2 | 12 | 374 | 3.43 | 4.34 | -0.36 | 1.08 | 83.2% | 0.384 |
| chronos2 | 24 | 374 | 3.66 | 4.54 | -0.57 | 1.12 | 82.9% | 0.896 |
| daily-naive-v1 | 1 | 376 | 4.18 | 5.23 | -0.19 | 2.09 | s.o. | 1.992 |
| daily-naive-v1 | 3 | 374 | 4.18 | 5.23 | -0.17 | 2.09 | s.o. | 0.954 |
| daily-naive-v1 | 6 | 374 | 4.14 | 5.21 | -0.13 | 2.07 | s.o. | 0.602 |
| daily-naive-v1 | 12 | 374 | 4.10 | 5.16 | -0.09 | 2.05 | s.o. | 0.459 |
| daily-naive-v1 | 24 | 374 | 4.09 | 5.15 | -0.09 | 2.05 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 376 | 4.18 | 5.23 | -0.19 | 1.31 | 88.6% | 1.992 |
| daily-naive-v1+conformal80 | 3 | 374 | 4.18 | 5.23 | -0.17 | 1.31 | 88.5% | 0.954 |
| daily-naive-v1+conformal80 | 6 | 374 | 4.14 | 5.21 | -0.13 | 1.30 | 86.4% | 0.602 |
| daily-naive-v1+conformal80 | 12 | 374 | 4.10 | 5.16 | -0.09 | 1.29 | 86.9% | 0.459 |
| daily-naive-v1+conformal80 | 24 | 374 | 4.09 | 5.15 | -0.09 | 1.29 | 86.4% | 1.000 |
| persistence-v1 | 1 | 376 | 2.10 | 2.75 | -0.02 | 1.05 | s.o. | 1.000 |
| persistence-v1 | 3 | 374 | 4.38 | 5.43 | -0.02 | 2.19 | s.o. | 1.000 |
| persistence-v1 | 6 | 374 | 6.88 | 8.11 | +0.03 | 3.44 | s.o. | 1.000 |
| persistence-v1 | 12 | 374 | 8.94 | 10.33 | +0.22 | 4.47 | s.o. | 1.000 |
| persistence-v1 | 24 | 374 | 4.09 | 5.15 | -0.09 | 2.05 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 376 | 2.10 | 2.75 | -0.02 | 0.68 | 79.8% | 1.000 |
| persistence-v1+conformal80 | 3 | 374 | 4.38 | 5.43 | -0.02 | 1.36 | 78.9% | 1.000 |
| persistence-v1+conformal80 | 6 | 374 | 6.88 | 8.11 | +0.03 | 2.00 | 80.2% | 1.000 |
| persistence-v1+conformal80 | 12 | 374 | 8.94 | 10.33 | +0.22 | 2.52 | 78.1% | 1.000 |
| persistence-v1+conformal80 | 24 | 374 | 4.09 | 5.15 | -0.09 | 1.29 | 86.4% | 1.000 |
| timesfm25 | 1 | 376 | 1.84 | 2.39 | -0.13 | 0.59 | 79.3% | 0.879 |
| timesfm25 | 3 | 374 | 2.90 | 3.79 | -0.27 | 0.94 | 75.9% | 0.664 |
| timesfm25 | 6 | 374 | 3.42 | 4.31 | -0.39 | 1.07 | 78.9% | 0.497 |
| timesfm25 | 12 | 374 | 3.40 | 4.27 | -0.48 | 1.06 | 84.8% | 0.380 |
| timesfm25 | 24 | 374 | 3.61 | 4.42 | -0.44 | 1.11 | 83.7% | 0.882 |
| weekly-naive-v1 | 1 | 376 | 4.59 | 5.93 | -0.93 | 2.29 | s.o. | 2.188 |
| weekly-naive-v1 | 3 | 374 | 4.58 | 5.93 | -0.91 | 2.29 | s.o. | 1.047 |
| weekly-naive-v1 | 6 | 374 | 4.61 | 5.95 | -0.94 | 2.30 | s.o. | 0.669 |
| weekly-naive-v1 | 12 | 374 | 4.61 | 5.95 | -0.95 | 2.30 | s.o. | 0.516 |
| weekly-naive-v1 | 24 | 374 | 4.80 | 6.15 | -1.17 | 2.40 | s.o. | 1.174 |
| weekly-naive-v1+conformal80 | 1 | 376 | 4.59 | 5.93 | -0.93 | 1.48 | 83.0% | 2.188 |
| weekly-naive-v1+conformal80 | 3 | 374 | 4.58 | 5.93 | -0.91 | 1.47 | 81.6% | 1.047 |
| weekly-naive-v1+conformal80 | 6 | 374 | 4.61 | 5.95 | -0.94 | 1.47 | 81.6% | 0.669 |
| weekly-naive-v1+conformal80 | 12 | 374 | 4.61 | 5.95 | -0.95 | 1.47 | 81.6% | 0.516 |
| weekly-naive-v1+conformal80 | 24 | 374 | 4.80 | 6.15 | -1.17 | 1.55 | 76.7% | 1.174 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| chronos2 | 1 | persistence-v1 | 376 | 1.93 | 2.10 | 0.920 | [-0.24 ; -0.08] |
| chronos2 | 3 | persistence-v1 | 374 | 3.02 | 4.38 | 0.689 | [-1.60 ; -1.08] |
| chronos2 | 6 | weekly-naive-v1 | 374 | 3.51 | 4.61 | 0.762 | [-1.79 ; -0.44] |
| chronos2 | 12 | weekly-naive-v1 | 374 | 3.43 | 4.61 | 0.745 | [-1.86 ; -0.50] |
| chronos2 | 24 | weekly-naive-v1 | 374 | 3.66 | 4.80 | 0.763 | [-1.82 ; -0.53] |
| timesfm25 | 1 | persistence-v1 | 376 | 1.84 | 2.10 | 0.879 | [-0.31 ; -0.17] |
| timesfm25 | 3 | persistence-v1 | 374 | 2.90 | 4.38 | 0.664 | [-1.69 ; -1.15] |
| timesfm25 | 6 | weekly-naive-v1 | 374 | 3.42 | 4.61 | 0.742 | [-1.89 ; -0.46] |
| timesfm25 | 12 | weekly-naive-v1 | 374 | 3.40 | 4.61 | 0.737 | [-2.02 ; -0.46] |
| timesfm25 | 24 | weekly-naive-v1 | 374 | 3.61 | 4.80 | 0.751 | [-1.91 ; -0.50] |
