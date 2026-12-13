# Backtest rolling-origin : boussole_archive_e63d96a438fb7eb1.csv (boussole) + github_archive_ef1d703a332a4277.csv (github)

Disponibilité : **reconstructed**. Généré le 2026-12-13T01:52:21.734032+00:00. Résultats rétrospectifs : ils ne valident aucune prévision prospective.

Archives réunies heure par heure : 51218394 (1490 heures en double, 0 conflit(s)), 51224541 (1490 heures en double, 0 conflit(s)), 51221364 (1490 heures en double, 0 conflit(s)).

Test limité aux origines dont la fenêtre de contexte est complète (règle d'abstention de TimesFM 2.5).

## 51218394, occupancy_pct

2723 heures, couverture 97.7%, 885 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 3.0 s, prévision en lot 0.01 ms par fenêtre, modèles 1085 Ko. Seconde moitié de la validation :
  - h=1 : MAE 4.06 (champion simple persistence-v1 : 4.14), couverture brute 80.5%, marge de calibration -0.10 ; itérations q10 90, q50 19, q90 1.
  - h=3 : MAE 7.13 (champion simple persistence-v1 : 8.33), couverture brute 78.8%, marge de calibration +0.73 ; itérations q10 33, q50 23, q90 50.
  - h=6 : MAE 10.01 (champion simple persistence-v1 : 11.72), couverture brute 79.2%, marge de calibration +0.65 ; itérations q10 35, q50 35, q90 42.
  - h=12 : MAE 13.98 (champion simple daily-naive-v1 : 15.11), couverture brute 74.1%, marge de calibration +1.57 ; itérations q10 133, q50 22, q90 43.
  - h=24 : MAE 13.40 (champion simple daily-naive-v1 : 14.80), couverture brute 74.9%, marge de calibration +2.17 ; itérations q10 136, q50 44, q90 34.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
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
| lightgbm | 1 | 177 | 4.39 | 5.83 | -0.23 | 1.43 | 73.4% | 0.965 |
| lightgbm | 3 | 177 | 8.29 | 10.30 | -0.38 | 2.58 | 73.4% | 0.860 |
| lightgbm | 6 | 177 | 11.22 | 13.34 | +0.09 | 3.45 | 72.9% | 0.776 |
| lightgbm | 12 | 177 | 15.55 | 18.27 | +0.23 | 4.62 | 66.7% | 0.779 |
| lightgbm | 24 | 177 | 13.31 | 16.33 | -2.35 | 4.22 | 75.7% | 0.762 |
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
| lightgbm | 1 | persistence-v1 | 177 | 4.39 | 4.55 | 0.965 | [-0.30 ; -0.00] |
| lightgbm | 3 | persistence-v1 | 177 | 8.29 | 9.64 | 0.860 | [-1.72 ; -0.45] |
| lightgbm | 6 | persistence-v1 | 177 | 11.22 | 14.45 | 0.776 | [-4.46 ; -0.52] |
| lightgbm | 12 | daily-naive-v1 | 177 | 15.55 | 17.45 | 0.891 | [-6.47 ; +2.65] |
| lightgbm | 24 | daily-naive-v1 | 177 | 13.31 | 17.46 | 0.762 | [-6.99 ; -2.32] |

## 51224541, occupancy_pct

2723 heures, couverture 98.1%, 1872 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 2.5 s, prévision en lot 0.01 ms par fenêtre, modèles 1273 Ko. Seconde moitié de la validation :
  - h=1 : MAE 6.14 (champion simple persistence-v1 : 6.14), couverture brute 80.2%, marge de calibration +0.01 ; itérations q10 76, q50 2, q90 117.
  - h=3 : MAE 10.13 (champion simple persistence-v1 : 10.89), couverture brute 79.4%, marge de calibration +0.18 ; itérations q10 41, q50 36, q90 33.
  - h=6 : MAE 13.30 (champion simple persistence-v1 : 15.63), couverture brute 73.9%, marge de calibration +1.62 ; itérations q10 45, q50 35, q90 29.
  - h=12 : MAE 15.73 (champion simple persistence-v1 : 18.68), couverture brute 77.4%, marge de calibration +1.62 ; itérations q10 154, q50 22, q90 23.
  - h=24 : MAE 15.50 (champion simple weekly-naive-v1 : 22.21), couverture brute 64.6%, marge de calibration +8.46 ; itérations q10 155, q50 42, q90 63.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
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
| lightgbm | 1 | 376 | 7.27 | 9.63 | +0.07 | 2.37 | 70.2% | 0.999 |
| lightgbm | 3 | 374 | 13.06 | 16.34 | -3.33 | 4.18 | 67.1% | 0.933 |
| lightgbm | 6 | 374 | 16.07 | 20.45 | -4.87 | 5.13 | 75.7% | 0.851 |
| lightgbm | 12 | 374 | 19.14 | 24.58 | -6.16 | 6.05 | 75.1% | 0.896 |
| lightgbm | 24 | 374 | 21.04 | 26.64 | -10.89 | 6.24 | 77.3% | 0.913 |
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
| lightgbm | 1 | persistence-v1 | 376 | 7.27 | 7.28 | 0.999 | [-0.01 ; +0.00] |
| lightgbm | 3 | persistence-v1 | 374 | 13.06 | 14.00 | 0.933 | [-1.32 ; -0.42] |
| lightgbm | 6 | persistence-v1 | 374 | 16.07 | 18.88 | 0.851 | [-3.52 ; -1.78] |
| lightgbm | 12 | persistence-v1 | 374 | 19.14 | 21.36 | 0.896 | [-3.26 ; -1.12] |
| lightgbm | 24 | weekly-naive-v1 | 374 | 21.04 | 21.24 | 0.991 | [-4.29 ; +3.95] |

## 51221364, occupancy_pct

2723 heures, couverture 98.1%, 1872 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 2.2 s, prévision en lot 0.01 ms par fenêtre, modèles 1245 Ko. Seconde moitié de la validation :
  - h=1 : MAE 10.29 (champion simple persistence-v1 : 10.31), couverture brute 77.1%, marge de calibration +0.87 ; itérations q10 136, q50 2, q90 34.
  - h=3 : MAE 17.45 (champion simple persistence-v1 : 18.74), couverture brute 77.4%, marge de calibration +2.33 ; itérations q10 28, q50 35, q90 13.
  - h=6 : MAE 20.30 (champion simple persistence-v1 : 23.88), couverture brute 75.9%, marge de calibration +3.84 ; itérations q10 66, q50 72, q90 36.
  - h=12 : MAE 22.66 (champion simple persistence-v1 : 28.27), couverture brute 74.7%, marge de calibration +4.97 ; itérations q10 118, q50 52, q90 36.
  - h=24 : MAE 24.90 (champion simple weekly-naive-v1 : 33.11), couverture brute 69.3%, marge de calibration +7.42 ; itérations q10 130, q50 68, q90 30.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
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
| lightgbm | 1 | 376 | 11.09 | 15.86 | -0.04 | 3.60 | 80.6% | 1.000 |
| lightgbm | 3 | 374 | 18.87 | 23.72 | -2.36 | 5.99 | 77.3% | 0.910 |
| lightgbm | 6 | 374 | 21.68 | 27.09 | -3.20 | 6.97 | 81.0% | 0.841 |
| lightgbm | 12 | 374 | 22.53 | 27.90 | -5.22 | 7.12 | 79.1% | 0.700 |
| lightgbm | 24 | 374 | 24.08 | 29.24 | -6.92 | 7.41 | 82.9% | 0.756 |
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
| lightgbm | 1 | persistence-v1 | 376 | 11.09 | 11.09 | 1.000 | [-0.01 ; +0.02] |
| lightgbm | 3 | persistence-v1 | 374 | 18.87 | 20.74 | 0.910 | [-2.68 ; -1.08] |
| lightgbm | 6 | persistence-v1 | 374 | 21.68 | 25.77 | 0.841 | [-5.64 ; -2.52] |
| lightgbm | 12 | persistence-v1 | 374 | 22.53 | 32.17 | 0.700 | [-11.86 ; -8.19] |
| lightgbm | 24 | weekly-naive-v1 | 374 | 24.08 | 34.90 | 0.690 | [-16.54 ; -5.87] |
