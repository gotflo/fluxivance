# Backtest rolling-origin : boussole_archive_e63d96a438fb7eb1.csv (boussole) + github_archive_ef1d703a332a4277.csv (github)

Disponibilité : **reconstructed**. Généré le 2026-12-13T01:51:11.301937+00:00. Résultats rétrospectifs : ils ne valident aucune prévision prospective.

Archives réunies heure par heure : 51218394 (1490 heures en double, 0 conflit(s)), 51224541 (1490 heures en double, 0 conflit(s)), 51221364 (1490 heures en double, 0 conflit(s)).

Test limité aux origines dont la fenêtre de contexte est complète (règle d'abstention de TimesFM 2.5).

## 51218394, patients_waiting

2723 heures, couverture 97.7%, 885 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 4.6 s, prévision en lot 0.03 ms par fenêtre, modèles 2183 Ko. Seconde moitié de la validation :
  - h=1 : MAE 2.28 (champion simple persistence-v1 : 2.69), couverture brute 75.8%, marge de calibration +0.33 ; itérations q10 83, q50 79, q90 51.
  - h=3 : MAE 4.01 (champion simple persistence-v1 : 5.53), couverture brute 70.6%, marge de calibration +1.12 ; itérations q10 179, q50 51, q90 87.
  - h=6 : MAE 5.12 (champion simple daily-naive-v1 : 7.23), couverture brute 67.8%, marge de calibration +1.97 ; itérations q10 140, q50 66, q90 84.
  - h=12 : MAE 5.90 (champion simple daily-naive-v1 : 7.19), couverture brute 63.9%, marge de calibration +3.41 ; itérations q10 196, q50 65, q90 85.
  - h=24 : MAE 6.12 (champion simple daily-naive-v1 : 7.05), couverture brute 74.9%, marge de calibration +0.89 ; itérations q10 57, q50 68, q90 226.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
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
| lightgbm | 1 | 177 | 2.40 | 3.14 | -0.01 | 0.76 | 83.6% | 0.824 |
| lightgbm | 3 | 177 | 3.95 | 4.98 | +0.00 | 1.21 | 83.6% | 0.616 |
| lightgbm | 6 | 177 | 5.59 | 6.88 | -0.15 | 1.73 | 78.0% | 0.508 |
| lightgbm | 12 | 177 | 7.05 | 8.62 | +0.24 | 2.15 | 84.2% | 0.431 |
| lightgbm | 24 | 177 | 7.26 | 9.46 | -0.07 | 2.49 | 67.8% | 0.714 |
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
| lightgbm | 1 | persistence-v1 | 177 | 2.40 | 2.92 | 0.824 | [-0.72 ; -0.30] |
| lightgbm | 3 | persistence-v1 | 177 | 3.95 | 6.41 | 0.616 | [-3.25 ; -1.53] |
| lightgbm | 6 | daily-naive-v1 | 177 | 5.59 | 10.82 | 0.517 | [-7.68 ; -2.61] |
| lightgbm | 12 | daily-naive-v1 | 177 | 7.05 | 10.49 | 0.673 | [-5.59 ; -1.38] |
| lightgbm | 24 | daily-naive-v1 | 177 | 7.26 | 10.17 | 0.714 | [-5.11 ; -1.60] |

## 51224541, patients_waiting

2723 heures, couverture 98.1%, 1872 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 3.8 s, prévision en lot 0.03 ms par fenêtre, modèles 3255 Ko. Seconde moitié de la validation :
  - h=1 : MAE 1.68 (champion simple persistence-v1 : 1.91), couverture brute 74.4%, marge de calibration +0.40 ; itérations q10 111, q50 111, q90 46.
  - h=3 : MAE 2.71 (champion simple persistence-v1 : 3.74), couverture brute 72.4%, marge de calibration +0.88 ; itérations q10 154, q50 61, q90 37.
  - h=6 : MAE 3.68 (champion simple daily-naive-v1 : 6.48), couverture brute 63.4%, marge de calibration +1.78 ; itérations q10 699, q50 74, q90 50.
  - h=12 : MAE 4.38 (champion simple daily-naive-v1 : 6.45), couverture brute 60.7%, marge de calibration +2.67 ; itérations q10 515, q50 132, q90 57.
  - h=24 : MAE 4.52 (champion simple daily-naive-v1 : 6.38), couverture brute 64.2%, marge de calibration +1.60 ; itérations q10 130, q50 66, q90 16.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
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
| lightgbm | 1 | 376 | 1.73 | 2.26 | -0.40 | 0.56 | 85.1% | 0.934 |
| lightgbm | 3 | 374 | 3.09 | 3.93 | -0.94 | 0.98 | 84.8% | 0.843 |
| lightgbm | 6 | 374 | 4.09 | 5.31 | -1.59 | 1.33 | 82.1% | 0.734 |
| lightgbm | 12 | 374 | 4.93 | 6.38 | -2.55 | 1.56 | 85.8% | 0.667 |
| lightgbm | 24 | 374 | 4.89 | 6.34 | -1.96 | 1.58 | 84.2% | 0.790 |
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
| lightgbm | 1 | persistence-v1 | 376 | 1.73 | 1.85 | 0.934 | [-0.17 ; -0.03] |
| lightgbm | 3 | persistence-v1 | 374 | 3.09 | 3.67 | 0.843 | [-0.80 ; -0.36] |
| lightgbm | 6 | daily-naive-v1 | 374 | 4.09 | 6.44 | 0.634 | [-3.25 ; -1.25] |
| lightgbm | 12 | daily-naive-v1 | 374 | 4.93 | 6.29 | 0.784 | [-2.22 ; -0.39] |
| lightgbm | 24 | daily-naive-v1 | 374 | 4.89 | 6.20 | 0.790 | [-2.15 ; -0.45] |

## 51221364, patients_waiting

2723 heures, couverture 98.1%, 1872 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 4.8 s, prévision en lot 0.05 ms par fenêtre, modèles 4891 Ko. Seconde moitié de la validation :
  - h=1 : MAE 1.35 (champion simple persistence-v1 : 1.60), couverture brute 76.4%, marge de calibration +0.14 ; itérations q10 132, q50 310, q90 121.
  - h=3 : MAE 2.21 (champion simple persistence-v1 : 3.25), couverture brute 70.4%, marge de calibration +0.59 ; itérations q10 259, q50 630, q90 91.
  - h=6 : MAE 2.64 (champion simple daily-naive-v1 : 3.69), couverture brute 71.2%, marge de calibration +0.79 ; itérations q10 231, q50 246, q90 70.
  - h=12 : MAE 2.81 (champion simple daily-naive-v1 : 3.51), couverture brute 66.9%, marge de calibration +0.94 ; itérations q10 346, q50 346, q90 120.
  - h=24 : MAE 2.64 (champion simple daily-naive-v1 : 3.62), couverture brute 71.6%, marge de calibration +0.46 ; itérations q10 172, q50 324, q90 19.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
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
| lightgbm | 1 | 376 | 1.49 | 1.90 | -0.17 | 0.46 | 77.9% | 0.846 |
| lightgbm | 3 | 374 | 2.43 | 3.17 | -0.44 | 0.78 | 77.5% | 0.629 |
| lightgbm | 6 | 374 | 2.88 | 3.69 | -0.83 | 0.91 | 80.2% | 0.473 |
| lightgbm | 12 | 374 | 3.08 | 3.93 | -0.60 | 0.92 | 82.1% | 0.396 |
| lightgbm | 24 | 374 | 2.87 | 3.64 | -0.54 | 0.88 | 85.6% | 0.861 |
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
| lightgbm | 1 | persistence-v1 | 376 | 1.49 | 1.76 | 0.846 | [-0.33 ; -0.17] |
| lightgbm | 3 | persistence-v1 | 374 | 2.43 | 3.87 | 0.629 | [-1.68 ; -1.12] |
| lightgbm | 6 | daily-naive-v1 | 374 | 2.88 | 3.54 | 0.815 | [-1.10 ; -0.13] |
| lightgbm | 12 | daily-naive-v1 | 374 | 3.08 | 3.45 | 0.893 | [-0.84 ; +0.11] |
| lightgbm | 24 | daily-naive-v1 | 374 | 2.87 | 3.33 | 0.861 | [-0.95 ; -0.08] |
