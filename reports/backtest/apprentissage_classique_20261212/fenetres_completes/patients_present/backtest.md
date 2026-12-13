# Backtest rolling-origin : boussole_archive_e63d96a438fb7eb1.csv (boussole) + github_archive_ef1d703a332a4277.csv (github)

Disponibilité : **reconstructed**. Généré le 2026-12-13T01:51:49.501592+00:00. Résultats rétrospectifs : ils ne valident aucune prévision prospective.

Archives réunies heure par heure : 51218394 (1490 heures en double, 0 conflit(s)), 51224541 (1490 heures en double, 0 conflit(s)), 51221364 (1490 heures en double, 0 conflit(s)).

Test limité aux origines dont la fenêtre de contexte est complète (règle d'abstention de TimesFM 2.5).

## 51218394, patients_present

2723 heures, couverture 97.7%, 885 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 7.9 s, prévision en lot 0.09 ms par fenêtre, modèles 6879 Ko. Seconde moitié de la validation :
  - h=1 : MAE 2.82 (champion simple persistence-v1 : 3.30), couverture brute 72.3%, marge de calibration +0.49 ; itérations q10 146, q50 51, q90 97.
  - h=3 : MAE 4.91 (champion simple persistence-v1 : 7.27), couverture brute 67.8%, marge de calibration +1.65 ; itérations q10 542, q50 101, q90 93.
  - h=6 : MAE 6.78 (champion simple weekly-naive-v1 : 8.48), couverture brute 70.6%, marge de calibration +1.77 ; itérations q10 299, q50 81, q90 76.
  - h=12 : MAE 8.12 (champion simple weekly-naive-v1 : 8.26), couverture brute 67.8%, marge de calibration +2.92 ; itérations q10 1056, q50 78, q90 79.
  - h=24 : MAE 7.93 (champion simple daily-naive-v1 : 10.39), couverture brute 67.5%, marge de calibration +2.60 ; itérations q10 1996, q50 25, q90 76.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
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
| lightgbm | 1 | 177 | 2.86 | 3.75 | -0.14 | 0.90 | 81.9% | 0.819 |
| lightgbm | 3 | 177 | 5.50 | 6.89 | -0.25 | 1.74 | 71.8% | 0.656 |
| lightgbm | 6 | 177 | 6.91 | 8.68 | -0.06 | 2.28 | 67.8% | 0.496 |
| lightgbm | 12 | 177 | 7.95 | 10.11 | -0.12 | 2.64 | 65.5% | 0.393 |
| lightgbm | 24 | 177 | 9.52 | 11.86 | -0.60 | 3.10 | 67.2% | 0.776 |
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
| lightgbm | 1 | persistence-v1 | 177 | 2.86 | 3.49 | 0.819 | [-0.84 ; -0.42] |
| lightgbm | 3 | persistence-v1 | 177 | 5.50 | 8.39 | 0.656 | [-3.63 ; -2.04] |
| lightgbm | 6 | weekly-naive-v1 | 177 | 6.91 | 8.75 | 0.790 | [-4.28 ; -0.14] |
| lightgbm | 12 | weekly-naive-v1 | 177 | 7.95 | 8.77 | 0.907 | [-3.53 ; +1.35] |
| lightgbm | 24 | daily-naive-v1 | 177 | 9.52 | 12.27 | 0.776 | [-4.65 ; -2.11] |

## 51224541, patients_present

2723 heures, couverture 98.1%, 1872 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 3.4 s, prévision en lot 0.02 ms par fenêtre, modèles 2512 Ko. Seconde moitié de la validation :
  - h=1 : MAE 2.13 (champion simple persistence-v1 : 2.27), couverture brute 74.8%, marge de calibration +0.32 ; itérations q10 227, q50 37, q90 40.
  - h=3 : MAE 3.28 (champion simple persistence-v1 : 4.32), couverture brute 75.9%, marge de calibration +0.72 ; itérations q10 100, q50 114, q90 41.
  - h=6 : MAE 4.77 (champion simple daily-naive-v1 : 7.53), couverture brute 67.7%, marge de calibration +2.19 ; itérations q10 207, q50 97, q90 59.
  - h=12 : MAE 5.75 (champion simple daily-naive-v1 : 7.58), couverture brute 59.9%, marge de calibration +2.88 ; itérations q10 438, q50 86, q90 41.
  - h=24 : MAE 5.80 (champion simple daily-naive-v1 : 7.63), couverture brute 72.4%, marge de calibration +1.40 ; itérations q10 202, q50 47, q90 5.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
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
| lightgbm | 1 | 376 | 2.12 | 2.80 | -0.30 | 0.68 | 84.3% | 0.962 |
| lightgbm | 3 | 374 | 3.80 | 5.01 | -1.62 | 1.21 | 85.8% | 0.874 |
| lightgbm | 6 | 374 | 5.21 | 6.99 | -2.79 | 1.70 | 83.7% | 0.776 |
| lightgbm | 12 | 374 | 6.74 | 8.84 | -4.57 | 2.14 | 86.6% | 0.798 |
| lightgbm | 24 | 374 | 6.41 | 8.63 | -3.04 | 2.13 | 81.3% | 0.874 |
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
| lightgbm | 1 | persistence-v1 | 376 | 2.12 | 2.20 | 0.962 | [-0.13 ; -0.02] |
| lightgbm | 3 | persistence-v1 | 374 | 3.80 | 4.34 | 0.874 | [-0.87 ; -0.16] |
| lightgbm | 6 | daily-naive-v1 | 374 | 5.21 | 7.46 | 0.699 | [-3.47 ; -0.76] |
| lightgbm | 12 | daily-naive-v1 | 374 | 6.74 | 7.21 | 0.935 | [-1.67 ; +0.95] |
| lightgbm | 24 | daily-naive-v1 | 374 | 6.41 | 7.33 | 0.874 | [-1.99 ; +0.05] |

## 51221364, patients_present

2723 heures, couverture 98.1%, 1872 couples (origine, horizon) appariés en test.

- lightgbm : apprentissage 3.8 s, prévision en lot 0.03 ms par fenêtre, modèles 3139 Ko. Seconde moitié de la validation :
  - h=1 : MAE 1.73 (champion simple persistence-v1 : 1.95), couverture brute 75.2%, marge de calibration +0.35 ; itérations q10 109, q50 88, q90 52.
  - h=3 : MAE 2.55 (champion simple persistence-v1 : 3.73), couverture brute 72.0%, marge de calibration +0.65 ; itérations q10 254, q50 186, q90 68.
  - h=6 : MAE 3.08 (champion simple weekly-naive-v1 : 4.16), couverture brute 75.1%, marge de calibration +0.52 ; itérations q10 229, q50 171, q90 61.
  - h=12 : MAE 3.27 (champion simple weekly-naive-v1 : 4.02), couverture brute 72.0%, marge de calibration +1.08 ; itérations q10 245, q50 186, q90 58.
  - h=24 : MAE 3.47 (champion simple weekly-naive-v1 : 4.00), couverture brute 68.1%, marge de calibration +1.34 ; itérations q10 316, q50 137, q90 28.

| Modèle | h | n | MAE | RMSE | Biais | Pinball | Couverture 80 % | MAE relative |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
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
| lightgbm | 1 | 376 | 1.88 | 2.42 | -0.17 | 0.59 | 81.4% | 0.899 |
| lightgbm | 3 | 374 | 2.94 | 3.72 | -0.48 | 0.93 | 78.1% | 0.672 |
| lightgbm | 6 | 374 | 3.38 | 4.35 | -0.90 | 1.10 | 77.3% | 0.491 |
| lightgbm | 12 | 374 | 3.42 | 4.38 | -0.94 | 1.12 | 82.1% | 0.383 |
| lightgbm | 24 | 374 | 3.76 | 4.78 | -1.12 | 1.16 | 85.3% | 0.918 |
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
| lightgbm | 1 | persistence-v1 | 376 | 1.88 | 2.10 | 0.899 | [-0.26 ; -0.13] |
| lightgbm | 3 | persistence-v1 | 374 | 2.94 | 4.38 | 0.672 | [-1.62 ; -1.17] |
| lightgbm | 6 | weekly-naive-v1 | 374 | 3.38 | 4.61 | 0.733 | [-1.87 ; -0.48] |
| lightgbm | 12 | weekly-naive-v1 | 374 | 3.42 | 4.61 | 0.743 | [-1.93 ; -0.43] |
| lightgbm | 24 | weekly-naive-v1 | 374 | 3.76 | 4.80 | 0.782 | [-1.85 ; -0.44] |
