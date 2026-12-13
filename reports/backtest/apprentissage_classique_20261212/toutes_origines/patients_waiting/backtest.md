# Backtest rolling-origin : boussole_archive_e63d96a438fb7eb1.csv (boussole) + github_archive_ef1d703a332a4277.csv (github)

Disponibilité : **reconstructed**. Généré le 2026-12-13T01:50:52.909551+00:00. Résultats rétrospectifs : ils ne valident aucune prévision prospective.

Archives réunies heure par heure : 51218394 (1490 heures en double, 0 conflit(s)), 51224541 (1490 heures en double, 0 conflit(s)), 51221364 (1490 heures en double, 0 conflit(s)).

## 51218394, patients_waiting

2723 heures, couverture 97.7%, 2319 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 4.6 s, prévision en lot 0.02 ms par fenêtre, modèles 2183 Ko. Seconde moitié de la validation :
  - h=1 : MAE 2.28 (champion simple persistence-v1 : 2.69), couverture brute 75.8%, marge de calibration +0.33 ; itérations q10 83, q50 79, q90 51.
  - h=3 : MAE 4.01 (champion simple persistence-v1 : 5.53), couverture brute 70.6%, marge de calibration +1.12 ; itérations q10 179, q50 51, q90 87.
  - h=6 : MAE 5.12 (champion simple daily-naive-v1 : 7.23), couverture brute 67.8%, marge de calibration +1.97 ; itérations q10 140, q50 66, q90 84.
  - h=12 : MAE 5.90 (champion simple daily-naive-v1 : 7.19), couverture brute 63.9%, marge de calibration +3.41 ; itérations q10 196, q50 65, q90 85.
  - h=24 : MAE 6.12 (champion simple daily-naive-v1 : 7.05), couverture brute 74.9%, marge de calibration +0.89 ; itérations q10 57, q50 68, q90 226.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| daily-naive-v1 | 1 | 475 | 9.91 | 12.95 | +0.03 | 4.95 | s.o. | 3.364 |
| daily-naive-v1 | 3 | 466 | 9.98 | 13.04 | -0.04 | 4.99 | s.o. | 1.513 |
| daily-naive-v1 | 6 | 454 | 10.01 | 13.12 | -0.13 | 5.00 | s.o. | 0.884 |
| daily-naive-v1 | 12 | 448 | 9.89 | 13.02 | -0.19 | 4.95 | s.o. | 0.625 |
| daily-naive-v1 | 24 | 476 | 9.89 | 12.94 | -0.13 | 4.94 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 475 | 9.91 | 12.95 | +0.03 | 3.37 | 64.4% | 3.364 |
| daily-naive-v1+conformal80 | 3 | 466 | 9.98 | 13.04 | -0.04 | 3.40 | 63.7% | 1.513 |
| daily-naive-v1+conformal80 | 6 | 454 | 10.01 | 13.12 | -0.13 | 3.43 | 63.7% | 0.884 |
| daily-naive-v1+conformal80 | 12 | 448 | 9.89 | 13.02 | -0.19 | 3.38 | 65.2% | 0.625 |
| daily-naive-v1+conformal80 | 24 | 476 | 9.89 | 12.94 | -0.13 | 3.39 | 63.4% | 1.000 |
| lightgbm | 1 | 475 | 2.44 | 3.10 | -0.24 | 0.77 | 81.3% | 0.827 |
| lightgbm | 3 | 466 | 4.25 | 5.29 | -0.56 | 1.30 | 79.8% | 0.644 |
| lightgbm | 6 | 454 | 6.11 | 7.44 | -1.23 | 1.88 | 78.4% | 0.539 |
| lightgbm | 12 | 448 | 7.27 | 9.25 | -1.57 | 2.28 | 81.9% | 0.460 |
| lightgbm | 24 | 476 | 7.46 | 9.66 | -1.40 | 2.51 | 67.4% | 0.755 |
| persistence-v1 | 1 | 475 | 2.95 | 3.78 | -0.23 | 1.47 | s.o. | 1.000 |
| persistence-v1 | 3 | 466 | 6.59 | 8.11 | -0.55 | 3.30 | s.o. | 1.000 |
| persistence-v1 | 6 | 454 | 11.33 | 13.76 | -0.93 | 5.66 | s.o. | 1.000 |
| persistence-v1 | 12 | 448 | 15.82 | 19.11 | +0.04 | 7.91 | s.o. | 1.000 |
| persistence-v1 | 24 | 476 | 9.89 | 12.94 | -0.13 | 4.94 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 475 | 2.95 | 3.78 | -0.23 | 0.93 | 86.1% | 1.000 |
| persistence-v1+conformal80 | 3 | 466 | 6.59 | 8.11 | -0.55 | 2.01 | 80.7% | 1.000 |
| persistence-v1+conformal80 | 6 | 454 | 11.33 | 13.76 | -0.93 | 3.38 | 74.0% | 1.000 |
| persistence-v1+conformal80 | 12 | 448 | 15.82 | 19.11 | +0.04 | 4.68 | 75.2% | 1.000 |
| persistence-v1+conformal80 | 24 | 476 | 9.89 | 12.94 | -0.13 | 3.39 | 63.4% | 1.000 |
| weekly-naive-v1 | 1 | 475 | 8.56 | 10.82 | -0.97 | 4.28 | s.o. | 2.906 |
| weekly-naive-v1 | 3 | 466 | 8.57 | 10.85 | -1.10 | 4.28 | s.o. | 1.300 |
| weekly-naive-v1 | 6 | 454 | 8.64 | 10.90 | -1.24 | 4.32 | s.o. | 0.763 |
| weekly-naive-v1 | 12 | 448 | 8.52 | 10.75 | -1.44 | 4.26 | s.o. | 0.539 |
| weekly-naive-v1 | 24 | 476 | 8.49 | 10.76 | -0.72 | 4.24 | s.o. | 0.858 |
| weekly-naive-v1+conformal80 | 1 | 475 | 8.56 | 10.82 | -0.97 | 2.66 | 78.7% | 2.906 |
| weekly-naive-v1+conformal80 | 3 | 466 | 8.57 | 10.85 | -1.10 | 2.67 | 78.3% | 1.300 |
| weekly-naive-v1+conformal80 | 6 | 454 | 8.64 | 10.90 | -1.24 | 2.69 | 78.2% | 0.763 |
| weekly-naive-v1+conformal80 | 12 | 448 | 8.52 | 10.75 | -1.44 | 2.65 | 78.3% | 0.539 |
| weekly-naive-v1+conformal80 | 24 | 476 | 8.49 | 10.76 | -0.72 | 2.66 | 78.2% | 0.858 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| lightgbm | 1 | persistence-v1 | 475 | 2.44 | 2.95 | 0.827 | [-0.66 ; -0.34] |
| lightgbm | 3 | persistence-v1 | 466 | 4.25 | 6.59 | 0.644 | [-2.86 ; -1.83] |
| lightgbm | 6 | daily-naive-v1 | 454 | 6.11 | 10.01 | 0.610 | [-5.37 ; -2.41] |
| lightgbm | 12 | daily-naive-v1 | 448 | 7.27 | 9.89 | 0.735 | [-3.88 ; -1.35] |
| lightgbm | 24 | daily-naive-v1 | 476 | 7.46 | 9.89 | 0.755 | [-3.66 ; -1.59] |

## 51224541, patients_waiting

2723 heures, couverture 98.1%, 2366 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 3.7 s, prévision en lot 0.03 ms par fenêtre, modèles 3255 Ko. Seconde moitié de la validation :
  - h=1 : MAE 1.68 (champion simple persistence-v1 : 1.91), couverture brute 74.4%, marge de calibration +0.40 ; itérations q10 111, q50 111, q90 46.
  - h=3 : MAE 2.71 (champion simple persistence-v1 : 3.74), couverture brute 72.4%, marge de calibration +0.88 ; itérations q10 154, q50 61, q90 37.
  - h=6 : MAE 3.68 (champion simple daily-naive-v1 : 6.48), couverture brute 63.4%, marge de calibration +1.78 ; itérations q10 699, q50 74, q90 50.
  - h=12 : MAE 4.38 (champion simple daily-naive-v1 : 6.45), couverture brute 60.7%, marge de calibration +2.67 ; itérations q10 515, q50 132, q90 57.
  - h=24 : MAE 4.52 (champion simple daily-naive-v1 : 6.38), couverture brute 64.2%, marge de calibration +1.60 ; itérations q10 130, q50 66, q90 16.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| daily-naive-v1 | 1 | 484 | 6.73 | 8.57 | -0.66 | 3.36 | s.o. | 3.614 |
| daily-naive-v1 | 3 | 476 | 6.70 | 8.55 | -0.74 | 3.35 | s.o. | 1.833 |
| daily-naive-v1 | 6 | 464 | 6.78 | 8.63 | -0.68 | 3.39 | s.o. | 1.219 |
| daily-naive-v1 | 12 | 458 | 6.59 | 8.37 | -0.38 | 3.29 | s.o. | 0.885 |
| daily-naive-v1 | 24 | 484 | 6.26 | 8.00 | +0.19 | 3.13 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 484 | 6.73 | 8.57 | -0.66 | 2.15 | 77.5% | 3.614 |
| daily-naive-v1+conformal80 | 3 | 476 | 6.70 | 8.55 | -0.74 | 2.14 | 77.5% | 1.833 |
| daily-naive-v1+conformal80 | 6 | 464 | 6.78 | 8.63 | -0.68 | 2.16 | 77.6% | 1.219 |
| daily-naive-v1+conformal80 | 12 | 458 | 6.59 | 8.37 | -0.38 | 2.08 | 78.6% | 0.885 |
| daily-naive-v1+conformal80 | 24 | 484 | 6.26 | 8.00 | +0.19 | 1.97 | 81.4% | 1.000 |
| lightgbm | 1 | 484 | 1.77 | 2.28 | -0.45 | 0.56 | 84.7% | 0.950 |
| lightgbm | 3 | 476 | 3.13 | 3.98 | -1.07 | 0.99 | 84.0% | 0.857 |
| lightgbm | 6 | 464 | 4.21 | 5.41 | -1.84 | 1.36 | 81.2% | 0.756 |
| lightgbm | 12 | 458 | 5.11 | 6.55 | -2.90 | 1.62 | 85.4% | 0.687 |
| lightgbm | 24 | 484 | 5.21 | 6.66 | -2.75 | 1.69 | 83.1% | 0.833 |
| persistence-v1 | 1 | 484 | 1.86 | 2.46 | -0.06 | 0.93 | s.o. | 1.000 |
| persistence-v1 | 3 | 476 | 3.66 | 4.67 | -0.25 | 1.83 | s.o. | 1.000 |
| persistence-v1 | 6 | 464 | 5.56 | 7.16 | -0.37 | 2.78 | s.o. | 1.000 |
| persistence-v1 | 12 | 458 | 7.44 | 9.43 | +0.06 | 3.72 | s.o. | 1.000 |
| persistence-v1 | 24 | 484 | 6.26 | 8.00 | +0.19 | 3.13 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 484 | 1.86 | 2.46 | -0.06 | 0.60 | 85.1% | 1.000 |
| persistence-v1+conformal80 | 3 | 476 | 3.66 | 4.67 | -0.25 | 1.15 | 85.5% | 1.000 |
| persistence-v1+conformal80 | 6 | 464 | 5.56 | 7.16 | -0.37 | 1.77 | 80.6% | 1.000 |
| persistence-v1+conformal80 | 12 | 458 | 7.44 | 9.43 | +0.06 | 2.33 | 82.8% | 1.000 |
| persistence-v1+conformal80 | 24 | 484 | 6.26 | 8.00 | +0.19 | 1.97 | 81.4% | 1.000 |
| weekly-naive-v1 | 1 | 484 | 6.71 | 8.49 | -0.91 | 3.35 | s.o. | 3.604 |
| weekly-naive-v1 | 3 | 476 | 6.72 | 8.51 | -0.97 | 3.36 | s.o. | 1.838 |
| weekly-naive-v1 | 6 | 464 | 6.70 | 8.52 | -0.98 | 3.35 | s.o. | 1.206 |
| weekly-naive-v1 | 12 | 458 | 6.90 | 8.70 | -0.86 | 3.45 | s.o. | 0.926 |
| weekly-naive-v1 | 24 | 484 | 6.92 | 8.67 | -0.75 | 3.46 | s.o. | 1.106 |
| weekly-naive-v1+conformal80 | 1 | 484 | 6.71 | 8.49 | -0.91 | 2.09 | 81.0% | 3.604 |
| weekly-naive-v1+conformal80 | 3 | 476 | 6.72 | 8.51 | -0.97 | 2.09 | 81.1% | 1.838 |
| weekly-naive-v1+conformal80 | 6 | 464 | 6.70 | 8.52 | -0.98 | 2.10 | 80.8% | 1.206 |
| weekly-naive-v1+conformal80 | 12 | 458 | 6.90 | 8.70 | -0.86 | 2.15 | 79.7% | 0.926 |
| weekly-naive-v1+conformal80 | 24 | 484 | 6.92 | 8.67 | -0.75 | 2.15 | 77.1% | 1.106 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| lightgbm | 1 | persistence-v1 | 484 | 1.77 | 1.86 | 0.950 | [-0.15 ; -0.02] |
| lightgbm | 3 | persistence-v1 | 476 | 3.13 | 3.66 | 0.857 | [-0.72 ; -0.30] |
| lightgbm | 6 | daily-naive-v1 | 464 | 4.21 | 6.78 | 0.620 | [-3.33 ; -1.53] |
| lightgbm | 12 | daily-naive-v1 | 458 | 5.11 | 6.59 | 0.776 | [-2.29 ; -0.66] |
| lightgbm | 24 | daily-naive-v1 | 484 | 5.21 | 6.26 | 0.833 | [-2.00 ; -0.29] |

## 51221364, patients_waiting

2723 heures, couverture 98.1%, 2373 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 5.0 s, prévision en lot 0.05 ms par fenêtre, modèles 4891 Ko. Seconde moitié de la validation :
  - h=1 : MAE 1.35 (champion simple persistence-v1 : 1.60), couverture brute 76.4%, marge de calibration +0.14 ; itérations q10 132, q50 310, q90 121.
  - h=3 : MAE 2.21 (champion simple persistence-v1 : 3.25), couverture brute 70.4%, marge de calibration +0.59 ; itérations q10 259, q50 630, q90 91.
  - h=6 : MAE 2.64 (champion simple daily-naive-v1 : 3.69), couverture brute 71.2%, marge de calibration +0.79 ; itérations q10 231, q50 246, q90 70.
  - h=12 : MAE 2.81 (champion simple daily-naive-v1 : 3.51), couverture brute 66.9%, marge de calibration +0.94 ; itérations q10 346, q50 346, q90 120.
  - h=24 : MAE 2.64 (champion simple daily-naive-v1 : 3.62), couverture brute 71.6%, marge de calibration +0.46 ; itérations q10 172, q50 324, q90 19.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| daily-naive-v1 | 1 | 486 | 3.88 | 4.97 | -0.26 | 1.94 | s.o. | 2.210 |
| daily-naive-v1 | 3 | 477 | 3.91 | 5.00 | -0.28 | 1.96 | s.o. | 1.036 |
| daily-naive-v1 | 6 | 465 | 3.91 | 4.98 | -0.35 | 1.95 | s.o. | 0.650 |
| daily-naive-v1 | 12 | 460 | 3.74 | 4.84 | -0.28 | 1.87 | s.o. | 0.486 |
| daily-naive-v1 | 24 | 485 | 3.82 | 4.91 | +0.15 | 1.91 | s.o. | 1.000 |
| daily-naive-v1+conformal80 | 1 | 486 | 3.88 | 4.97 | -0.26 | 1.20 | 79.2% | 2.210 |
| daily-naive-v1+conformal80 | 3 | 477 | 3.91 | 5.00 | -0.28 | 1.21 | 79.0% | 1.036 |
| daily-naive-v1+conformal80 | 6 | 465 | 3.91 | 4.98 | -0.35 | 1.20 | 79.4% | 0.650 |
| daily-naive-v1+conformal80 | 12 | 460 | 3.74 | 4.84 | -0.28 | 1.16 | 81.3% | 0.486 |
| daily-naive-v1+conformal80 | 24 | 485 | 3.82 | 4.91 | +0.15 | 1.19 | 80.2% | 1.000 |
| lightgbm | 1 | 486 | 1.56 | 1.97 | -0.31 | 0.48 | 78.0% | 0.888 |
| lightgbm | 3 | 477 | 2.71 | 3.53 | -0.99 | 0.83 | 77.1% | 0.718 |
| lightgbm | 6 | 465 | 3.22 | 4.13 | -1.30 | 1.02 | 75.7% | 0.536 |
| lightgbm | 12 | 460 | 3.65 | 4.68 | -1.23 | 1.09 | 75.0% | 0.474 |
| lightgbm | 24 | 485 | 3.41 | 4.41 | -1.04 | 1.03 | 82.1% | 0.891 |
| persistence-v1 | 1 | 486 | 1.76 | 2.29 | -0.05 | 0.88 | s.o. | 1.000 |
| persistence-v1 | 3 | 477 | 3.78 | 4.69 | -0.21 | 1.89 | s.o. | 1.000 |
| persistence-v1 | 6 | 465 | 6.01 | 7.16 | -0.41 | 3.00 | s.o. | 1.000 |
| persistence-v1 | 12 | 460 | 7.69 | 8.95 | -0.05 | 3.85 | s.o. | 1.000 |
| persistence-v1 | 24 | 485 | 3.82 | 4.91 | +0.15 | 1.91 | s.o. | 1.000 |
| persistence-v1+conformal80 | 1 | 486 | 1.76 | 2.29 | -0.05 | 0.55 | 87.2% | 1.000 |
| persistence-v1+conformal80 | 3 | 477 | 3.78 | 4.69 | -0.21 | 1.14 | 77.6% | 1.000 |
| persistence-v1+conformal80 | 6 | 465 | 6.01 | 7.16 | -0.41 | 1.73 | 76.3% | 1.000 |
| persistence-v1+conformal80 | 12 | 460 | 7.69 | 8.95 | -0.05 | 2.10 | 83.5% | 1.000 |
| persistence-v1+conformal80 | 24 | 485 | 3.82 | 4.91 | +0.15 | 1.19 | 80.2% | 1.000 |
| weekly-naive-v1 | 1 | 486 | 4.37 | 5.87 | -1.36 | 2.19 | s.o. | 2.491 |
| weekly-naive-v1 | 3 | 477 | 4.41 | 5.91 | -1.40 | 2.21 | s.o. | 1.169 |
| weekly-naive-v1 | 6 | 465 | 4.44 | 5.94 | -1.49 | 2.22 | s.o. | 0.739 |
| weekly-naive-v1 | 12 | 460 | 4.35 | 5.83 | -1.51 | 2.17 | s.o. | 0.565 |
| weekly-naive-v1 | 24 | 485 | 4.42 | 5.93 | -1.01 | 2.21 | s.o. | 1.157 |
| weekly-naive-v1+conformal80 | 1 | 486 | 4.37 | 5.87 | -1.36 | 1.44 | 72.4% | 2.491 |
| weekly-naive-v1+conformal80 | 3 | 477 | 4.41 | 5.91 | -1.40 | 1.46 | 71.9% | 1.169 |
| weekly-naive-v1+conformal80 | 6 | 465 | 4.44 | 5.94 | -1.49 | 1.47 | 71.6% | 0.739 |
| weekly-naive-v1+conformal80 | 12 | 460 | 4.35 | 5.83 | -1.51 | 1.44 | 72.0% | 0.565 |
| weekly-naive-v1+conformal80 | 24 | 485 | 4.42 | 5.93 | -1.01 | 1.46 | 72.8% | 1.157 |

Challengers contre le champion simple de chaque horizon, choisi sur la validation :

| Challenger | h | Champion | n | MAE | MAE champion | Rapport | Écart IC 90 % |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| lightgbm | 1 | persistence-v1 | 486 | 1.56 | 1.76 | 0.888 | [-0.28 ; -0.08] |
| lightgbm | 3 | persistence-v1 | 477 | 2.71 | 3.78 | 0.718 | [-1.47 ; -0.67] |
| lightgbm | 6 | daily-naive-v1 | 465 | 3.22 | 3.91 | 0.825 | [-1.10 ; -0.08] |
| lightgbm | 12 | daily-naive-v1 | 460 | 3.65 | 3.74 | 0.975 | [-0.62 ; +0.52] |
| lightgbm | 24 | daily-naive-v1 | 485 | 3.41 | 3.82 | 0.891 | [-0.97 ; +0.22] |
