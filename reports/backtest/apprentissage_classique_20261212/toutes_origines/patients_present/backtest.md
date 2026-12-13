# Backtest rolling-origin : boussole_archive_e63d96a438fb7eb1.csv (boussole) + github_archive_ef1d703a332a4277.csv (github)

Disponibilité : **reconstructed**. Généré le 2026-12-13T01:51:29.062379+00:00. Résultats rétrospectifs : ils ne valident aucune prévision prospective.

Archives réunies heure par heure : 51218394 (1490 heures en double, 0 conflit(s)), 51224541 (1490 heures en double, 0 conflit(s)), 51221364 (1490 heures en double, 0 conflit(s)).

## 51218394, patients_present

2723 heures, couverture 97.7%, 2319 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 8.7 s, prévision en lot 0.10 ms par fenêtre, modèles 6879 Ko. Seconde moitié de la validation :
  - h=1 : MAE 2.82 (champion simple persistence-v1 : 3.30), couverture brute 72.3%, marge de calibration +0.49 ; itérations q10 146, q50 51, q90 97.
  - h=3 : MAE 4.91 (champion simple persistence-v1 : 7.27), couverture brute 67.8%, marge de calibration +1.65 ; itérations q10 542, q50 101, q90 93.
  - h=6 : MAE 6.78 (champion simple weekly-naive-v1 : 8.48), couverture brute 70.6%, marge de calibration +1.77 ; itérations q10 299, q50 81, q90 76.
  - h=12 : MAE 8.12 (champion simple weekly-naive-v1 : 8.26), couverture brute 67.8%, marge de calibration +2.92 ; itérations q10 1056, q50 78, q90 79.
  - h=24 : MAE 7.93 (champion simple daily-naive-v1 : 10.39), couverture brute 67.5%, marge de calibration +2.60 ; itérations q10 1996, q50 25, q90 76.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| daily-naive-v1 | 1 | 475 | 13.17 | 17.00 | -0.57 | 6.58 | s.o. | 3.429 |
| daily-naive-v1 | 3 | 466 | 13.34 | 17.13 | -0.68 | 6.67 | s.o. | 1.564 |
| daily-naive-v1 | 6 | 454 | 13.24 | 17.02 | -0.83 | 6.62 | s.o. | 0.934 |
| daily-naive-v1 | 12 | 448 | 12.97 | 16.82 | -0.68 | 6.49 | s.o. | 0.668 |
| daily-naive-v1 | 24 | 476 | 13.22 | 17.05 | -0.59 | 6.61 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 475 | 13.17 | 17.00 | -0.57 | 4.36 | 68.0% | 3.429 |
| daily-naive-v1+conformal80 | 3 | 466 | 13.34 | 17.13 | -0.68 | 4.44 | 65.7% | 1.564 |
| daily-naive-v1+conformal80 | 6 | 454 | 13.24 | 17.02 | -0.83 | 4.40 | 65.9% | 0.934 |
| daily-naive-v1+conformal80 | 12 | 448 | 12.97 | 16.82 | -0.68 | 4.32 | 67.4% | 0.668 |
| daily-naive-v1+conformal80 | 24 | 476 | 13.22 | 17.05 | -0.59 | 4.48 | 63.9% | 1.000 |
| lightgbm | 1 | 475 | 3.28 | 4.20 | -0.49 | 1.02 | 77.9% | 0.855 |
| lightgbm | 3 | 466 | 6.17 | 7.79 | -1.31 | 1.95 | 71.9% | 0.724 |
| lightgbm | 6 | 454 | 8.37 | 10.33 | -1.56 | 2.69 | 64.1% | 0.591 |
| lightgbm | 12 | 448 | 9.53 | 12.02 | -1.47 | 3.07 | 65.4% | 0.491 |
| lightgbm | 24 | 476 | 11.29 | 14.16 | -1.62 | 3.65 | 61.3% | 0.854 |
| persistence-v1 | 1 | 475 | 3.84 | 4.98 | -0.21 | 1.92 | s.o. | 1.000 |
| persistence-v1 | 3 | 466 | 8.53 | 11.08 | -0.47 | 4.26 | s.o. | 1.000 |
| persistence-v1 | 6 | 454 | 14.17 | 17.53 | -0.61 | 7.08 | s.o. | 1.000 |
| persistence-v1 | 12 | 448 | 19.41 | 23.52 | -0.10 | 9.71 | s.o. | 1.000 |
| persistence-v1 | 24 | 476 | 13.22 | 17.05 | -0.59 | 6.61 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 475 | 3.84 | 4.98 | -0.21 | 1.23 | 83.2% | 1.000 |
| persistence-v1+conformal80 | 3 | 466 | 8.53 | 11.08 | -0.47 | 2.76 | 76.2% | 1.000 |
| persistence-v1+conformal80 | 6 | 454 | 14.17 | 17.53 | -0.61 | 4.40 | 74.9% | 1.000 |
| persistence-v1+conformal80 | 12 | 448 | 19.41 | 23.52 | -0.10 | 5.93 | 75.0% | 1.000 |
| persistence-v1+conformal80 | 24 | 476 | 13.22 | 17.05 | -0.59 | 4.48 | 63.9% | 1.000 |
| weekly-naive-v1 | 1 | 475 | 10.81 | 13.78 | -1.01 | 5.41 | s.o. | 2.815 |
| weekly-naive-v1 | 3 | 466 | 10.83 | 13.80 | -1.19 | 5.42 | s.o. | 1.270 |
| weekly-naive-v1 | 6 | 454 | 10.83 | 13.83 | -1.40 | 5.42 | s.o. | 0.764 |
| weekly-naive-v1 | 12 | 448 | 10.81 | 13.84 | -1.52 | 5.41 | s.o. | 0.557 |
| weekly-naive-v1 | 24 | 476 | 10.92 | 13.88 | -1.40 | 5.46 | s.o. | 0.826 |
| weekly-naive-v1+conformal80 | 1 | 475 | 10.81 | 13.78 | -1.01 | 3.51 | 70.5% | 2.815 |
| weekly-naive-v1+conformal80 | 3 | 466 | 10.83 | 13.80 | -1.19 | 3.51 | 70.8% | 1.270 |
| weekly-naive-v1+conformal80 | 6 | 454 | 10.83 | 13.83 | -1.40 | 3.52 | 70.7% | 0.764 |
| weekly-naive-v1+conformal80 | 12 | 448 | 10.81 | 13.84 | -1.52 | 3.52 | 71.0% | 0.557 |
| weekly-naive-v1+conformal80 | 24 | 476 | 10.92 | 13.88 | -1.40 | 3.56 | 67.6% | 0.826 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| lightgbm | 1 | persistence-v1 | 475 | 3.28 | 3.84 | 0.855 | [-0.72 ; -0.35] |
| lightgbm | 3 | persistence-v1 | 466 | 6.17 | 8.53 | 0.724 | [-3.01 ; -1.60] |
| lightgbm | 6 | weekly-naive-v1 | 454 | 8.37 | 10.83 | 0.773 | [-3.86 ; -1.28] |
| lightgbm | 12 | weekly-naive-v1 | 448 | 9.53 | 10.81 | 0.881 | [-3.07 ; +0.23] |
| lightgbm | 24 | daily-naive-v1 | 476 | 11.29 | 13.22 | 0.854 | [-3.15 ; -0.86] |

## 51224541, patients_present

2723 heures, couverture 98.1%, 2366 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 3.1 s, prévision en lot 0.02 ms par fenêtre, modèles 2512 Ko. Seconde moitié de la validation :
  - h=1 : MAE 2.13 (champion simple persistence-v1 : 2.27), couverture brute 74.8%, marge de calibration +0.32 ; itérations q10 227, q50 37, q90 40.
  - h=3 : MAE 3.28 (champion simple persistence-v1 : 4.32), couverture brute 75.9%, marge de calibration +0.72 ; itérations q10 100, q50 114, q90 41.
  - h=6 : MAE 4.77 (champion simple daily-naive-v1 : 7.53), couverture brute 67.7%, marge de calibration +2.19 ; itérations q10 207, q50 97, q90 59.
  - h=12 : MAE 5.75 (champion simple daily-naive-v1 : 7.58), couverture brute 59.9%, marge de calibration +2.88 ; itérations q10 438, q50 86, q90 41.
  - h=24 : MAE 5.80 (champion simple daily-naive-v1 : 7.63), couverture brute 72.4%, marge de calibration +1.40 ; itérations q10 202, q50 47, q90 5.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| daily-naive-v1 | 1 | 484 | 8.31 | 10.79 | -0.85 | 4.15 | s.o. | 3.660 |
| daily-naive-v1 | 3 | 476 | 8.23 | 10.70 | -0.93 | 4.12 | s.o. | 1.899 |
| daily-naive-v1 | 6 | 464 | 8.20 | 10.69 | -0.91 | 4.10 | s.o. | 1.223 |
| daily-naive-v1 | 12 | 458 | 7.92 | 10.43 | -0.49 | 3.96 | s.o. | 0.897 |
| daily-naive-v1 | 24 | 484 | 7.99 | 10.42 | +0.23 | 3.99 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 484 | 8.31 | 10.79 | -0.85 | 2.80 | 70.9% | 3.660 |
| daily-naive-v1+conformal80 | 3 | 476 | 8.23 | 10.70 | -0.93 | 2.77 | 71.4% | 1.899 |
| daily-naive-v1+conformal80 | 6 | 464 | 8.20 | 10.69 | -0.91 | 2.76 | 71.8% | 1.223 |
| daily-naive-v1+conformal80 | 12 | 458 | 7.92 | 10.43 | -0.49 | 2.64 | 74.0% | 0.897 |
| daily-naive-v1+conformal80 | 24 | 484 | 7.99 | 10.42 | +0.23 | 2.63 | 75.0% | 1.000 |
| lightgbm | 1 | 484 | 2.18 | 2.87 | -0.37 | 0.70 | 83.9% | 0.959 |
| lightgbm | 3 | 476 | 3.97 | 5.22 | -1.97 | 1.26 | 85.9% | 0.916 |
| lightgbm | 6 | 464 | 5.61 | 7.38 | -3.15 | 1.81 | 83.2% | 0.837 |
| lightgbm | 12 | 458 | 7.18 | 9.33 | -4.94 | 2.28 | 84.1% | 0.813 |
| lightgbm | 24 | 484 | 6.98 | 9.22 | -3.93 | 2.33 | 78.3% | 0.873 |
| persistence-v1 | 1 | 484 | 2.27 | 3.01 | -0.05 | 1.14 | s.o. | 1.000 |
| persistence-v1 | 3 | 476 | 4.34 | 5.67 | -0.19 | 2.17 | s.o. | 1.000 |
| persistence-v1 | 6 | 464 | 6.70 | 8.83 | -0.25 | 3.35 | s.o. | 1.000 |
| persistence-v1 | 12 | 458 | 8.83 | 11.64 | +0.07 | 4.42 | s.o. | 1.000 |
| persistence-v1 | 24 | 484 | 7.99 | 10.42 | +0.23 | 3.99 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 484 | 2.27 | 3.01 | -0.05 | 0.74 | 87.2% | 1.000 |
| persistence-v1+conformal80 | 3 | 476 | 4.34 | 5.67 | -0.19 | 1.40 | 87.6% | 1.000 |
| persistence-v1+conformal80 | 6 | 464 | 6.70 | 8.83 | -0.25 | 2.19 | 82.8% | 1.000 |
| persistence-v1+conformal80 | 12 | 458 | 8.83 | 11.64 | +0.07 | 2.90 | 83.8% | 1.000 |
| persistence-v1+conformal80 | 24 | 484 | 7.99 | 10.42 | +0.23 | 2.63 | 75.0% | 1.000 |
| weekly-naive-v1 | 1 | 484 | 7.74 | 10.22 | -1.43 | 3.87 | s.o. | 3.407 |
| weekly-naive-v1 | 3 | 476 | 7.73 | 10.19 | -1.46 | 3.86 | s.o. | 1.782 |
| weekly-naive-v1 | 6 | 464 | 7.60 | 10.11 | -1.48 | 3.80 | s.o. | 1.134 |
| weekly-naive-v1 | 12 | 458 | 7.88 | 10.40 | -1.20 | 3.94 | s.o. | 0.892 |
| weekly-naive-v1 | 24 | 484 | 8.10 | 10.54 | -1.24 | 4.05 | s.o. | 1.014 |
| weekly-naive-v1+conformal80 | 1 | 484 | 7.74 | 10.22 | -1.43 | 2.53 | 74.6% | 3.407 |
| weekly-naive-v1+conformal80 | 3 | 476 | 7.73 | 10.19 | -1.46 | 2.52 | 74.8% | 1.782 |
| weekly-naive-v1+conformal80 | 6 | 464 | 7.60 | 10.11 | -1.48 | 2.49 | 75.4% | 1.134 |
| weekly-naive-v1+conformal80 | 12 | 458 | 7.88 | 10.40 | -1.20 | 2.60 | 72.1% | 0.892 |
| weekly-naive-v1+conformal80 | 24 | 484 | 8.10 | 10.54 | -1.24 | 2.63 | 71.9% | 1.014 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| lightgbm | 1 | persistence-v1 | 484 | 2.18 | 2.27 | 0.959 | [-0.14 ; -0.03] |
| lightgbm | 3 | persistence-v1 | 476 | 3.97 | 4.34 | 0.916 | [-0.71 ; +0.05] |
| lightgbm | 6 | daily-naive-v1 | 464 | 5.61 | 8.20 | 0.684 | [-3.74 ; -1.24] |
| lightgbm | 12 | daily-naive-v1 | 458 | 7.18 | 7.92 | 0.907 | [-1.94 ; +0.53] |
| lightgbm | 24 | daily-naive-v1 | 484 | 6.98 | 7.99 | 0.873 | [-2.00 ; -0.13] |

## 51221364, patients_present

2723 heures, couverture 98.1%, 2373 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 3.5 s, prévision en lot 0.03 ms par fenêtre, modèles 3139 Ko. Seconde moitié de la validation :
  - h=1 : MAE 1.73 (champion simple persistence-v1 : 1.95), couverture brute 75.2%, marge de calibration +0.35 ; itérations q10 109, q50 88, q90 52.
  - h=3 : MAE 2.55 (champion simple persistence-v1 : 3.73), couverture brute 72.0%, marge de calibration +0.65 ; itérations q10 254, q50 186, q90 68.
  - h=6 : MAE 3.08 (champion simple weekly-naive-v1 : 4.16), couverture brute 75.1%, marge de calibration +0.52 ; itérations q10 229, q50 171, q90 61.
  - h=12 : MAE 3.27 (champion simple weekly-naive-v1 : 4.02), couverture brute 72.0%, marge de calibration +1.08 ; itérations q10 245, q50 186, q90 58.
  - h=24 : MAE 3.47 (champion simple weekly-naive-v1 : 4.00), couverture brute 68.1%, marge de calibration +1.34 ; itérations q10 316, q50 137, q90 28.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| daily-naive-v1 | 1 | 486 | 4.57 | 5.73 | -0.44 | 2.29 | s.o. | 2.191 |
| daily-naive-v1 | 3 | 477 | 4.59 | 5.75 | -0.45 | 2.30 | s.o. | 1.060 |
| daily-naive-v1 | 6 | 465 | 4.55 | 5.72 | -0.51 | 2.27 | s.o. | 0.677 |
| daily-naive-v1 | 12 | 460 | 4.41 | 5.56 | -0.37 | 2.21 | s.o. | 0.505 |
| daily-naive-v1 | 24 | 485 | 4.57 | 5.75 | +0.07 | 2.29 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 486 | 4.57 | 5.73 | -0.44 | 1.42 | 85.0% | 2.191 |
| daily-naive-v1+conformal80 | 3 | 477 | 4.59 | 5.75 | -0.45 | 1.43 | 84.9% | 1.060 |
| daily-naive-v1+conformal80 | 6 | 465 | 4.55 | 5.72 | -0.51 | 1.42 | 82.8% | 0.677 |
| daily-naive-v1+conformal80 | 12 | 460 | 4.41 | 5.56 | -0.37 | 1.38 | 84.1% | 0.505 |
| daily-naive-v1+conformal80 | 24 | 485 | 4.57 | 5.75 | +0.07 | 1.44 | 82.1% | 1.000 |
| lightgbm | 1 | 486 | 1.97 | 2.52 | -0.42 | 0.61 | 81.9% | 0.944 |
| lightgbm | 3 | 477 | 3.26 | 4.12 | -1.03 | 1.02 | 76.5% | 0.752 |
| lightgbm | 6 | 465 | 4.09 | 5.32 | -1.85 | 1.28 | 73.1% | 0.608 |
| lightgbm | 12 | 460 | 4.30 | 5.66 | -2.06 | 1.32 | 80.2% | 0.492 |
| lightgbm | 24 | 485 | 4.27 | 5.41 | -1.43 | 1.29 | 83.3% | 0.934 |
| persistence-v1 | 1 | 486 | 2.09 | 2.74 | -0.04 | 1.04 | s.o. | 1.000 |
| persistence-v1 | 3 | 477 | 4.33 | 5.39 | -0.11 | 2.17 | s.o. | 1.000 |
| persistence-v1 | 6 | 465 | 6.72 | 7.94 | -0.31 | 3.36 | s.o. | 1.000 |
| persistence-v1 | 12 | 460 | 8.73 | 10.18 | -0.01 | 4.37 | s.o. | 1.000 |
| persistence-v1 | 24 | 485 | 4.57 | 5.75 | +0.07 | 2.29 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 486 | 2.09 | 2.74 | -0.04 | 0.68 | 79.4% | 1.000 |
| persistence-v1+conformal80 | 3 | 477 | 4.33 | 5.39 | -0.11 | 1.34 | 79.9% | 1.000 |
| persistence-v1+conformal80 | 6 | 465 | 6.72 | 7.94 | -0.31 | 1.97 | 81.7% | 1.000 |
| persistence-v1+conformal80 | 12 | 460 | 8.73 | 10.18 | -0.01 | 2.49 | 78.9% | 1.000 |
| persistence-v1+conformal80 | 24 | 485 | 4.57 | 5.75 | +0.07 | 1.44 | 82.1% | 1.000 |
| weekly-naive-v1 | 1 | 486 | 5.45 | 6.98 | -1.86 | 2.73 | s.o. | 2.614 |
| weekly-naive-v1 | 3 | 477 | 5.45 | 6.99 | -1.84 | 2.72 | s.o. | 1.257 |
| weekly-naive-v1 | 6 | 465 | 5.50 | 7.05 | -1.91 | 2.75 | s.o. | 0.819 |
| weekly-naive-v1 | 12 | 460 | 5.50 | 7.05 | -1.99 | 2.75 | s.o. | 0.629 |
| weekly-naive-v1 | 24 | 485 | 5.52 | 7.03 | -1.71 | 2.76 | s.o. | 1.207 |
| weekly-naive-v1+conformal80 | 1 | 486 | 5.45 | 6.98 | -1.86 | 1.77 | 76.7% | 2.614 |
| weekly-naive-v1+conformal80 | 3 | 477 | 5.45 | 6.99 | -1.84 | 1.76 | 75.1% | 1.257 |
| weekly-naive-v1+conformal80 | 6 | 465 | 5.50 | 7.05 | -1.91 | 1.78 | 74.4% | 0.819 |
| weekly-naive-v1+conformal80 | 12 | 460 | 5.50 | 7.05 | -1.99 | 1.78 | 74.3% | 0.629 |
| weekly-naive-v1+conformal80 | 24 | 485 | 5.52 | 7.03 | -1.71 | 1.82 | 71.3% | 1.207 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| lightgbm | 1 | persistence-v1 | 486 | 1.97 | 2.09 | 0.944 | [-0.22 ; +0.02] |
| lightgbm | 3 | persistence-v1 | 477 | 3.26 | 4.33 | 0.752 | [-1.43 ; -0.64] |
| lightgbm | 6 | weekly-naive-v1 | 465 | 4.09 | 5.50 | 0.743 | [-2.09 ; -0.78] |
| lightgbm | 12 | weekly-naive-v1 | 460 | 4.30 | 5.50 | 0.782 | [-1.90 ; -0.62] |
| lightgbm | 24 | weekly-naive-v1 | 485 | 4.27 | 5.52 | 0.774 | [-1.97 ; -0.75] |
