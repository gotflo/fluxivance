# Backtest rolling-origin : boussole_archive_e63d96a438fb7eb1.csv (boussole) + github_archive_ef1d703a332a4277.csv (github)

Disponibilité : **reconstructed**. Généré le 2026-12-13T01:52:09.319295+00:00. Résultats rétrospectifs : ils ne valident aucune prévision prospective.

Archives réunies heure par heure : 51218394 (1490 heures en double, 0 conflit(s)), 51224541 (1490 heures en double, 0 conflit(s)), 51221364 (1490 heures en double, 0 conflit(s)).

## 51218394, occupancy_pct

2723 heures, couverture 97.7%, 2319 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 3.6 s, prévision en lot 0.01 ms par fenêtre, modèles 1085 Ko. Seconde moitié de la validation :
  - h=1 : MAE 4.06 (champion simple persistence-v1 : 4.14), couverture brute 80.5%, marge de calibration -0.10 ; itérations q10 90, q50 19, q90 1.
  - h=3 : MAE 7.13 (champion simple persistence-v1 : 8.33), couverture brute 78.8%, marge de calibration +0.73 ; itérations q10 33, q50 23, q90 50.
  - h=6 : MAE 10.01 (champion simple persistence-v1 : 11.72), couverture brute 79.2%, marge de calibration +0.65 ; itérations q10 35, q50 35, q90 42.
  - h=12 : MAE 13.98 (champion simple daily-naive-v1 : 15.11), couverture brute 74.1%, marge de calibration +1.57 ; itérations q10 133, q50 22, q90 43.
  - h=24 : MAE 13.40 (champion simple daily-naive-v1 : 14.80), couverture brute 74.9%, marge de calibration +2.17 ; itérations q10 136, q50 44, q90 34.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| daily-naive-v1 | 1 | 475 | 16.07 | 21.25 | -1.00 | 8.03 | s.o. | 3.493 |
| daily-naive-v1 | 3 | 466 | 16.20 | 21.46 | -1.24 | 8.10 | s.o. | 1.717 |
| daily-naive-v1 | 6 | 454 | 16.14 | 21.35 | -1.84 | 8.07 | s.o. | 1.148 |
| daily-naive-v1 | 12 | 448 | 16.28 | 21.64 | -1.88 | 8.14 | s.o. | 0.844 |
| daily-naive-v1 | 24 | 476 | 16.38 | 21.60 | -1.78 | 8.19 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 475 | 16.07 | 21.25 | -1.00 | 5.28 | 81.7% | 3.493 |
| daily-naive-v1+conformal80 | 3 | 466 | 16.20 | 21.46 | -1.24 | 5.33 | 81.3% | 1.717 |
| daily-naive-v1+conformal80 | 6 | 454 | 16.14 | 21.35 | -1.84 | 5.30 | 81.3% | 1.148 |
| daily-naive-v1+conformal80 | 12 | 448 | 16.28 | 21.64 | -1.88 | 5.38 | 79.9% | 0.844 |
| daily-naive-v1+conformal80 | 24 | 476 | 16.38 | 21.60 | -1.78 | 5.40 | 78.4% | 1.000 |
| lightgbm | 1 | 475 | 4.51 | 5.86 | -0.27 | 1.44 | 73.5% | 0.981 |
| lightgbm | 3 | 466 | 8.47 | 10.71 | -0.63 | 2.66 | 74.0% | 0.898 |
| lightgbm | 6 | 454 | 11.41 | 14.31 | -0.66 | 3.61 | 75.3% | 0.811 |
| lightgbm | 12 | 448 | 15.01 | 18.28 | -0.30 | 4.55 | 67.0% | 0.778 |
| lightgbm | 24 | 476 | 13.12 | 17.13 | -1.81 | 4.37 | 74.4% | 0.801 |
| persistence-v1 | 1 | 475 | 4.60 | 6.08 | -0.13 | 2.30 | s.o. | 1.000 |
| persistence-v1 | 3 | 466 | 9.43 | 12.11 | -0.41 | 4.72 | s.o. | 1.000 |
| persistence-v1 | 6 | 454 | 14.07 | 17.72 | -0.81 | 7.03 | s.o. | 1.000 |
| persistence-v1 | 12 | 448 | 19.30 | 23.94 | -0.89 | 9.65 | s.o. | 1.000 |
| persistence-v1 | 24 | 476 | 16.38 | 21.60 | -1.78 | 8.19 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 475 | 4.60 | 6.08 | -0.13 | 1.48 | 81.9% | 1.000 |
| persistence-v1+conformal80 | 3 | 466 | 9.43 | 12.11 | -0.41 | 3.01 | 75.3% | 1.000 |
| persistence-v1+conformal80 | 6 | 454 | 14.07 | 17.72 | -0.81 | 4.48 | 71.1% | 1.000 |
| persistence-v1+conformal80 | 12 | 448 | 19.30 | 23.94 | -0.89 | 6.09 | 69.9% | 1.000 |
| persistence-v1+conformal80 | 24 | 476 | 16.38 | 21.60 | -1.78 | 5.40 | 78.4% | 1.000 |
| weekly-naive-v1 | 1 | 475 | 18.75 | 23.20 | +1.60 | 9.37 | s.o. | 4.076 |
| weekly-naive-v1 | 3 | 466 | 18.82 | 23.30 | +1.55 | 9.41 | s.o. | 1.995 |
| weekly-naive-v1 | 6 | 454 | 18.93 | 23.40 | +1.30 | 9.46 | s.o. | 1.346 |
| weekly-naive-v1 | 12 | 448 | 18.12 | 22.73 | +0.90 | 9.06 | s.o. | 0.939 |
| weekly-naive-v1 | 24 | 476 | 17.92 | 22.46 | -0.04 | 8.96 | s.o. | 1.094 |
| weekly-naive-v1+conformal80 | 1 | 475 | 18.75 | 23.20 | +1.60 | 6.18 | 66.7% | 4.076 |
| weekly-naive-v1+conformal80 | 3 | 466 | 18.82 | 23.30 | +1.55 | 6.19 | 66.5% | 1.995 |
| weekly-naive-v1+conformal80 | 6 | 454 | 18.93 | 23.40 | +1.30 | 6.22 | 66.5% | 1.346 |
| weekly-naive-v1+conformal80 | 12 | 448 | 18.12 | 22.73 | +0.90 | 5.97 | 69.2% | 0.939 |
| weekly-naive-v1+conformal80 | 24 | 476 | 17.92 | 22.46 | -0.04 | 5.79 | 70.4% | 1.094 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| lightgbm | 1 | persistence-v1 | 475 | 4.51 | 4.60 | 0.981 | [-0.18 ; -0.01] |
| lightgbm | 3 | persistence-v1 | 466 | 8.47 | 9.43 | 0.898 | [-1.33 ; -0.65] |
| lightgbm | 6 | persistence-v1 | 454 | 11.41 | 14.07 | 0.811 | [-3.82 ; -1.61] |
| lightgbm | 12 | daily-naive-v1 | 448 | 15.01 | 16.28 | 0.922 | [-4.11 ; +1.40] |
| lightgbm | 24 | daily-naive-v1 | 476 | 13.12 | 16.38 | 0.801 | [-5.13 ; -1.88] |

## 51224541, occupancy_pct

2723 heures, couverture 98.1%, 2366 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 2.3 s, prévision en lot 0.01 ms par fenêtre, modèles 1273 Ko. Seconde moitié de la validation :
  - h=1 : MAE 6.14 (champion simple persistence-v1 : 6.14), couverture brute 80.2%, marge de calibration +0.01 ; itérations q10 76, q50 2, q90 117.
  - h=3 : MAE 10.13 (champion simple persistence-v1 : 10.89), couverture brute 79.4%, marge de calibration +0.18 ; itérations q10 41, q50 36, q90 33.
  - h=6 : MAE 13.30 (champion simple persistence-v1 : 15.63), couverture brute 73.9%, marge de calibration +1.62 ; itérations q10 45, q50 35, q90 29.
  - h=12 : MAE 15.73 (champion simple persistence-v1 : 18.68), couverture brute 77.4%, marge de calibration +1.62 ; itérations q10 154, q50 22, q90 23.
  - h=24 : MAE 15.50 (champion simple weekly-naive-v1 : 22.21), couverture brute 64.6%, marge de calibration +8.46 ; itérations q10 155, q50 42, q90 63.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| daily-naive-v1 | 1 | 484 | 25.58 | 31.84 | -1.48 | 12.79 | s.o. | 3.426 |
| daily-naive-v1 | 3 | 476 | 25.36 | 31.48 | -1.79 | 12.68 | s.o. | 1.741 |
| daily-naive-v1 | 6 | 464 | 24.90 | 30.99 | -1.78 | 12.45 | s.o. | 1.235 |
| daily-naive-v1 | 12 | 458 | 25.15 | 31.48 | -0.63 | 12.58 | s.o. | 1.073 |
| daily-naive-v1 | 24 | 484 | 25.63 | 31.91 | +0.18 | 12.82 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 484 | 25.58 | 31.84 | -1.48 | 8.05 | 69.6% | 3.426 |
| daily-naive-v1+conformal80 | 3 | 476 | 25.36 | 31.48 | -1.79 | 7.95 | 69.7% | 1.741 |
| daily-naive-v1+conformal80 | 6 | 464 | 24.90 | 30.99 | -1.78 | 7.81 | 70.9% | 1.235 |
| daily-naive-v1+conformal80 | 12 | 458 | 25.15 | 31.48 | -0.63 | 7.95 | 71.0% | 1.073 |
| daily-naive-v1+conformal80 | 24 | 484 | 25.63 | 31.91 | +0.18 | 8.08 | 69.4% | 1.000 |
| lightgbm | 1 | 484 | 7.46 | 10.32 | +0.06 | 2.47 | 69.0% | 1.000 |
| lightgbm | 3 | 476 | 13.87 | 17.70 | -3.61 | 4.49 | 65.3% | 0.953 |
| lightgbm | 6 | 464 | 17.70 | 22.91 | -5.08 | 5.74 | 72.6% | 0.878 |
| lightgbm | 12 | 458 | 21.28 | 27.25 | -6.20 | 6.78 | 70.7% | 0.908 |
| lightgbm | 24 | 484 | 23.03 | 29.27 | -11.81 | 6.91 | 72.3% | 0.898 |
| persistence-v1 | 1 | 484 | 7.47 | 10.33 | +0.02 | 3.73 | s.o. | 1.000 |
| persistence-v1 | 3 | 476 | 14.56 | 19.05 | -0.02 | 7.28 | s.o. | 1.000 |
| persistence-v1 | 6 | 464 | 20.17 | 26.12 | +0.41 | 10.08 | s.o. | 1.000 |
| persistence-v1 | 12 | 458 | 23.44 | 30.13 | +0.33 | 11.72 | s.o. | 1.000 |
| persistence-v1 | 24 | 484 | 25.63 | 31.91 | +0.18 | 12.82 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 484 | 7.47 | 10.33 | +0.02 | 2.54 | 72.5% | 1.000 |
| persistence-v1+conformal80 | 3 | 476 | 14.56 | 19.05 | -0.02 | 4.72 | 73.1% | 1.000 |
| persistence-v1+conformal80 | 6 | 464 | 20.17 | 26.12 | +0.41 | 6.55 | 75.9% | 1.000 |
| persistence-v1+conformal80 | 12 | 458 | 23.44 | 30.13 | +0.33 | 7.58 | 71.8% | 1.000 |
| persistence-v1+conformal80 | 24 | 484 | 25.63 | 31.91 | +0.18 | 8.08 | 69.4% | 1.000 |
| weekly-naive-v1 | 1 | 484 | 22.40 | 27.46 | -4.60 | 11.20 | s.o. | 3.000 |
| weekly-naive-v1 | 3 | 476 | 22.29 | 27.30 | -4.76 | 11.14 | s.o. | 1.531 |
| weekly-naive-v1 | 6 | 464 | 22.20 | 27.05 | -4.62 | 11.10 | s.o. | 1.101 |
| weekly-naive-v1 | 12 | 458 | 23.18 | 28.33 | -3.33 | 11.59 | s.o. | 0.989 |
| weekly-naive-v1 | 24 | 484 | 23.18 | 28.44 | -3.15 | 11.59 | s.o. | 0.904 |
| weekly-naive-v1+conformal80 | 1 | 484 | 22.40 | 27.46 | -4.60 | 6.98 | 73.3% | 3.000 |
| weekly-naive-v1+conformal80 | 3 | 476 | 22.29 | 27.30 | -4.76 | 6.93 | 73.5% | 1.531 |
| weekly-naive-v1+conformal80 | 6 | 464 | 22.20 | 27.05 | -4.62 | 6.87 | 74.1% | 1.101 |
| weekly-naive-v1+conformal80 | 12 | 458 | 23.18 | 28.33 | -3.33 | 7.23 | 72.1% | 0.989 |
| weekly-naive-v1+conformal80 | 24 | 484 | 23.18 | 28.44 | -3.15 | 7.27 | 71.5% | 0.904 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| lightgbm | 1 | persistence-v1 | 484 | 7.46 | 7.47 | 1.000 | [-0.01 ; +0.00] |
| lightgbm | 3 | persistence-v1 | 476 | 13.87 | 14.56 | 0.953 | [-1.08 ; -0.07] |
| lightgbm | 6 | persistence-v1 | 464 | 17.70 | 20.17 | 0.878 | [-3.53 ; -1.34] |
| lightgbm | 12 | persistence-v1 | 458 | 21.28 | 23.44 | 0.908 | [-3.06 ; -1.11] |
| lightgbm | 24 | weekly-naive-v1 | 484 | 23.03 | 23.18 | 0.993 | [-3.46 ; +3.67] |

## 51221364, occupancy_pct

2723 heures, couverture 98.1%, 2373 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 2.2 s, prévision en lot 0.01 ms par fenêtre, modèles 1245 Ko. Seconde moitié de la validation :
  - h=1 : MAE 10.29 (champion simple persistence-v1 : 10.31), couverture brute 77.1%, marge de calibration +0.87 ; itérations q10 136, q50 2, q90 34.
  - h=3 : MAE 17.45 (champion simple persistence-v1 : 18.74), couverture brute 77.4%, marge de calibration +2.33 ; itérations q10 28, q50 35, q90 13.
  - h=6 : MAE 20.30 (champion simple persistence-v1 : 23.88), couverture brute 75.9%, marge de calibration +3.84 ; itérations q10 66, q50 72, q90 36.
  - h=12 : MAE 22.66 (champion simple persistence-v1 : 28.27), couverture brute 74.7%, marge de calibration +4.97 ; itérations q10 118, q50 52, q90 36.
  - h=24 : MAE 24.90 (champion simple weekly-naive-v1 : 33.11), couverture brute 69.3%, marge de calibration +7.42 ; itérations q10 130, q50 68, q90 30.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| daily-naive-v1 | 1 | 486 | 30.06 | 37.97 | -1.62 | 15.03 | s.o. | 2.704 |
| daily-naive-v1 | 3 | 477 | 30.26 | 38.20 | -1.47 | 15.13 | s.o. | 1.471 |
| daily-naive-v1 | 6 | 465 | 30.19 | 38.14 | -1.20 | 15.09 | s.o. | 1.192 |
| daily-naive-v1 | 12 | 460 | 29.95 | 37.87 | -0.77 | 14.97 | s.o. | 0.961 |
| daily-naive-v1 | 24 | 485 | 30.45 | 38.21 | -0.94 | 15.22 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 486 | 30.06 | 37.97 | -1.62 | 9.33 | 89.3% | 2.704 |
| daily-naive-v1+conformal80 | 3 | 477 | 30.26 | 38.20 | -1.47 | 9.38 | 89.1% | 1.471 |
| daily-naive-v1+conformal80 | 6 | 465 | 30.19 | 38.14 | -1.20 | 9.38 | 89.0% | 1.192 |
| daily-naive-v1+conformal80 | 12 | 460 | 29.95 | 37.87 | -0.77 | 9.33 | 89.3% | 0.961 |
| daily-naive-v1+conformal80 | 24 | 485 | 30.45 | 38.21 | -0.94 | 9.41 | 89.1% | 1.000 |
| lightgbm | 1 | 486 | 11.11 | 15.83 | +0.13 | 3.61 | 82.1% | 1.000 |
| lightgbm | 3 | 477 | 18.79 | 23.74 | -2.78 | 5.97 | 76.7% | 0.913 |
| lightgbm | 6 | 465 | 22.49 | 27.96 | -6.28 | 7.11 | 81.5% | 0.888 |
| lightgbm | 12 | 460 | 23.60 | 29.05 | -8.57 | 7.31 | 80.7% | 0.757 |
| lightgbm | 24 | 485 | 24.00 | 29.09 | -8.71 | 7.43 | 85.4% | 0.788 |
| persistence-v1 | 1 | 486 | 11.12 | 15.87 | +0.12 | 5.56 | s.o. | 1.000 |
| persistence-v1 | 3 | 477 | 20.58 | 26.92 | -0.03 | 10.29 | s.o. | 1.000 |
| persistence-v1 | 6 | 465 | 25.33 | 33.82 | -0.70 | 12.66 | s.o. | 1.000 |
| persistence-v1 | 12 | 460 | 31.17 | 37.75 | +0.03 | 15.59 | s.o. | 1.000 |
| persistence-v1 | 24 | 485 | 30.45 | 38.21 | -0.94 | 15.22 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 486 | 11.12 | 15.87 | +0.12 | 3.73 | 83.7% | 1.000 |
| persistence-v1+conformal80 | 3 | 477 | 20.58 | 26.92 | -0.03 | 6.61 | 81.8% | 1.000 |
| persistence-v1+conformal80 | 6 | 465 | 25.33 | 33.82 | -0.70 | 8.13 | 87.5% | 1.000 |
| persistence-v1+conformal80 | 12 | 460 | 31.17 | 37.75 | +0.03 | 9.32 | 91.1% | 1.000 |
| persistence-v1+conformal80 | 24 | 485 | 30.45 | 38.21 | -0.94 | 9.41 | 89.1% | 1.000 |
| weekly-naive-v1 | 1 | 486 | 33.40 | 42.77 | -5.39 | 16.70 | s.o. | 3.005 |
| weekly-naive-v1 | 3 | 477 | 33.22 | 42.63 | -5.46 | 16.61 | s.o. | 1.615 |
| weekly-naive-v1 | 6 | 465 | 33.46 | 42.88 | -5.84 | 16.73 | s.o. | 1.321 |
| weekly-naive-v1 | 12 | 460 | 33.42 | 42.96 | -5.93 | 16.71 | s.o. | 1.072 |
| weekly-naive-v1 | 24 | 485 | 33.14 | 42.43 | -6.60 | 16.57 | s.o. | 1.088 |
| weekly-naive-v1+conformal80 | 1 | 486 | 33.40 | 42.77 | -5.39 | 10.61 | 79.2% | 3.005 |
| weekly-naive-v1+conformal80 | 3 | 477 | 33.22 | 42.63 | -5.46 | 10.57 | 79.7% | 1.615 |
| weekly-naive-v1+conformal80 | 6 | 465 | 33.46 | 42.88 | -5.84 | 10.66 | 78.9% | 1.321 |
| weekly-naive-v1+conformal80 | 12 | 460 | 33.42 | 42.96 | -5.93 | 10.66 | 79.1% | 1.072 |
| weekly-naive-v1+conformal80 | 24 | 485 | 33.14 | 42.43 | -6.60 | 10.52 | 79.8% | 1.088 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| lightgbm | 1 | persistence-v1 | 486 | 11.11 | 11.12 | 1.000 | [-0.02 ; +0.02] |
| lightgbm | 3 | persistence-v1 | 477 | 18.79 | 20.58 | 0.913 | [-2.47 ; -1.21] |
| lightgbm | 6 | persistence-v1 | 465 | 22.49 | 25.33 | 0.888 | [-4.72 ; -0.89] |
| lightgbm | 12 | persistence-v1 | 460 | 23.60 | 31.17 | 0.757 | [-10.20 ; -3.98] |
| lightgbm | 24 | weekly-naive-v1 | 485 | 24.00 | 33.14 | 0.724 | [-13.53 ; -4.61] |
