# Rejeu sur les relevés reçus

Paquet `lightgbm-20261213T0800Z-185333153a94`, lots du 2026-12-13T08:00:00+00:00 au 2026-12-20T08:00:00+00:00. Résultat rétrospectif : aucune prévision n'a été scellée avant son échéance.

| Horizon | MAE LightGBM / persistance | Mieux | Égal | Moins bien | Couverture à 80 % |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 h | 1.063 | 0 | 6 | 3 | 79.6% |
| 3 h | 1.005 | 1 | 8 | 0 | 75.5% |
| 6 h | 0.897 | 2 | 7 | 0 | 69.5% |

Contre le modèle simple qui résiste le mieux, choisi après coup pour chaque combinaison :

| Horizon | MAE LightGBM / meilleur simple | Mieux | Égal | Moins bien |
| ---: | ---: | ---: | ---: | ---: |
| 1 h | 1.063 | 0 | 6 | 3 |
| 3 h | 1.005 | 1 | 8 | 0 |
| 6 h | 0.936 | 3 | 5 | 1 |

| Site | Mesure | Horizon | Meilleur simple | n | MAE LightGBM | MAE simple | Verdict |
| --- | --- | ---: | --- | ---: | ---: | ---: | --- |
| 51218394 | occupancy_pct | 1 h | persistence-v1 | 162 | 4.53 | 4.44 | égal |
| 51218394 | occupancy_pct | 3 h | persistence-v1 | 160 | 9.14 | 8.86 | égal |
| 51218394 | occupancy_pct | 6 h | persistence-v1 | 157 | 12.30 | 12.31 | égal |
| 51218394 | patients_present | 1 h | persistence-v1 | 118 | 4.01 | 4.01 | égal |
| 51218394 | patients_present | 3 h | persistence-v1 | 108 | 9.77 | 10.29 | égal |
| 51218394 | patients_present | 6 h | persistence-v1 | 105 | 12.56 | 15.61 | mieux |
| 51218394 | patients_waiting | 1 h | persistence-v1 | 118 | 2.74 | 2.67 | égal |
| 51218394 | patients_waiting | 3 h | persistence-v1 | 108 | 6.00 | 6.90 | mieux |
| 51218394 | patients_waiting | 6 h | persistence-v1 | 105 | 7.79 | 11.62 | mieux |
| 51221364 | occupancy_pct | 1 h | persistence-v1 | 162 | 10.51 | 9.49 | moins bien |
| 51221364 | occupancy_pct | 3 h | persistence-v1 | 160 | 17.25 | 16.64 | égal |
| 51221364 | occupancy_pct | 6 h | persistence-v1 | 157 | 22.93 | 23.08 | égal |
| 51221364 | patients_present | 1 h | persistence-v1 | 118 | 1.84 | 1.83 | égal |
| 51221364 | patients_present | 3 h | persistence-v1 | 108 | 3.33 | 3.38 | égal |
| 51221364 | patients_present | 6 h | persistence-v1 | 105 | 4.68 | 5.49 | égal |
| 51221364 | patients_waiting | 1 h | persistence-v1 | 118 | 1.45 | 1.30 | moins bien |
| 51221364 | patients_waiting | 3 h | persistence-v1 | 108 | 2.50 | 2.44 | égal |
| 51221364 | patients_waiting | 6 h | daily-naive-v2 | 87 | 3.87 | 3.31 | moins bien |
| 51224541 | occupancy_pct | 1 h | persistence-v1 | 162 | 6.01 | 6.02 | égal |
| 51224541 | occupancy_pct | 3 h | persistence-v1 | 160 | 11.17 | 11.13 | égal |
| 51224541 | occupancy_pct | 6 h | persistence-v1 | 157 | 13.95 | 15.20 | égal |
| 51224541 | patients_present | 1 h | persistence-v1 | 118 | 1.81 | 1.54 | moins bien |
| 51224541 | patients_present | 3 h | persistence-v1 | 108 | 3.77 | 3.36 | égal |
| 51224541 | patients_present | 6 h | daily-naive-v2 | 87 | 6.52 | 5.06 | égal |
| 51224541 | patients_waiting | 1 h | persistence-v1 | 118 | 1.43 | 1.26 | égal |
| 51224541 | patients_waiting | 3 h | persistence-v1 | 108 | 2.64 | 2.54 | égal |
| 51224541 | patients_waiting | 6 h | weekly-naive-v2 | 56 | 3.74 | 4.29 | mieux |

Contre le dernier relevé connu (persistance) :

| Site | Mesure | Horizon | n | MAE LightGBM | MAE persistance | Écart IC 90 % | Biais | Couverture | Verdict |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | --- |
| 51218394 | occupancy_pct | 1 h | 162 | 4.53 | 4.44 | [-0.22 ; +0.32] | +0.14 | 78.4% | égal |
| 51218394 | occupancy_pct | 3 h | 160 | 9.14 | 8.86 | [-0.85 ; +1.06] | +0.53 | 74.4% | égal |
| 51218394 | occupancy_pct | 6 h | 157 | 12.30 | 12.31 | [-2.57 ; +1.63] | +1.37 | 63.7% | égal |
| 51218394 | patients_present | 1 h | 118 | 4.01 | 4.01 | [-0.29 ; +0.15] | -0.99 | 72.0% | égal |
| 51218394 | patients_present | 3 h | 108 | 9.77 | 10.29 | [-2.32 ; +0.39] | -1.94 | 67.6% | égal |
| 51218394 | patients_present | 6 h | 105 | 12.56 | 15.61 | [-5.17 ; -1.78] | -1.24 | 61.9% | mieux |
| 51218394 | patients_waiting | 1 h | 118 | 2.74 | 2.67 | [-0.27 ; +0.22] | -0.70 | 75.4% | égal |
| 51218394 | patients_waiting | 3 h | 108 | 6.00 | 6.90 | [-2.40 ; -0.01] | -1.68 | 62.0% | mieux |
| 51218394 | patients_waiting | 6 h | 105 | 7.79 | 11.62 | [-6.73 ; -1.90] | -1.28 | 53.3% | mieux |
| 51221364 | occupancy_pct | 1 h | 162 | 10.51 | 9.49 | [+0.39 ; +1.91] | -1.26 | 75.3% | moins bien |
| 51221364 | occupancy_pct | 3 h | 160 | 17.25 | 16.64 | [-1.03 ; +2.46] | -1.77 | 73.8% | égal |
| 51221364 | occupancy_pct | 6 h | 157 | 22.93 | 23.08 | [-5.39 ; +4.37] | -0.25 | 66.9% | égal |
| 51221364 | patients_present | 1 h | 118 | 1.84 | 1.83 | [-0.06 ; +0.08] | -0.23 | 68.6% | égal |
| 51221364 | patients_present | 3 h | 108 | 3.33 | 3.38 | [-0.39 ; +0.35] | -0.89 | 75.0% | égal |
| 51221364 | patients_present | 6 h | 105 | 4.68 | 5.49 | [-1.33 ; +0.07] | -0.28 | 71.4% | égal |
| 51221364 | patients_waiting | 1 h | 118 | 1.45 | 1.30 | [+0.01 ; +0.27] | -0.09 | 78.8% | moins bien |
| 51221364 | patients_waiting | 3 h | 108 | 2.50 | 2.44 | [-0.16 ; +0.27] | -0.34 | 82.4% | égal |
| 51221364 | patients_waiting | 6 h | 105 | 3.61 | 3.72 | [-0.62 ; +0.40] | -0.05 | 81.0% | égal |
| 51224541 | occupancy_pct | 1 h | 162 | 6.01 | 6.02 | [-0.04 ; +0.01] | +0.10 | 87.0% | égal |
| 51224541 | occupancy_pct | 3 h | 160 | 11.17 | 11.13 | [-1.07 ; +0.85] | -0.39 | 86.9% | égal |
| 51224541 | occupancy_pct | 6 h | 157 | 13.95 | 15.20 | [-3.38 ; +0.33] | +0.03 | 87.3% | égal |
| 51224541 | patients_present | 1 h | 118 | 1.81 | 1.54 | [+0.13 ; +0.34] | -0.73 | 91.5% | moins bien |
| 51224541 | patients_present | 3 h | 108 | 3.77 | 3.36 | [-0.11 ; +0.66] | -1.44 | 72.2% | égal |
| 51224541 | patients_present | 6 h | 105 | 6.86 | 6.25 | [-0.39 ; +1.39] | -1.56 | 66.7% | égal |
| 51224541 | patients_waiting | 1 h | 118 | 1.43 | 1.26 | [-0.00 ; +0.26] | -0.38 | 89.0% | égal |
| 51224541 | patients_waiting | 3 h | 108 | 2.64 | 2.54 | [-0.35 ; +0.33] | -0.63 | 85.2% | égal |
| 51224541 | patients_waiting | 6 h | 105 | 4.00 | 4.77 | [-1.57 ; +0.08] | -0.57 | 73.3% | égal |

| Mesure | Modèle | Résultat | Nombre |
| --- | --- | --- | ---: |
| occupancy_pct | daily-naive-v1 | incomplete_valid_week | 1485 |
| occupancy_pct | daily-naive-v2 | missing_seasonal_reference | 36 |
| occupancy_pct | daily-naive-v2 | prévision | 1449 |
| occupancy_pct | lightgbm | prévision | 1485 |
| occupancy_pct | persistence-v1 | prévision | 1485 |
| occupancy_pct | weekly-naive-v1 | incomplete_valid_week | 1485 |
| occupancy_pct | weekly-naive-v2 | missing_seasonal_reference | 738 |
| occupancy_pct | weekly-naive-v2 | prévision | 747 |
| patients_present | daily-naive-v1 | incomplete_valid_week | 1152 |
| patients_present | daily-naive-v1 | missing_or_invalid_origin | 333 |
| patients_present | daily-naive-v2 | missing_or_invalid_origin | 333 |
| patients_present | daily-naive-v2 | missing_seasonal_reference | 303 |
| patients_present | daily-naive-v2 | prévision | 849 |
| patients_present | lightgbm | missing_or_invalid_origin | 333 |
| patients_present | lightgbm | prévision | 1152 |
| patients_present | persistence-v1 | missing_or_invalid_origin | 333 |
| patients_present | persistence-v1 | prévision | 1152 |
| patients_present | weekly-naive-v1 | incomplete_valid_week | 1152 |
| patients_present | weekly-naive-v1 | missing_or_invalid_origin | 333 |
| patients_present | weekly-naive-v2 | missing_or_invalid_origin | 333 |
| patients_present | weekly-naive-v2 | missing_seasonal_reference | 591 |
| patients_present | weekly-naive-v2 | prévision | 561 |
| patients_waiting | daily-naive-v1 | incomplete_valid_week | 1152 |
| patients_waiting | daily-naive-v1 | missing_or_invalid_origin | 333 |
| patients_waiting | daily-naive-v2 | missing_or_invalid_origin | 333 |
| patients_waiting | daily-naive-v2 | missing_seasonal_reference | 303 |
| patients_waiting | daily-naive-v2 | prévision | 849 |
| patients_waiting | lightgbm | missing_or_invalid_origin | 333 |
| patients_waiting | lightgbm | prévision | 1152 |
| patients_waiting | persistence-v1 | missing_or_invalid_origin | 333 |
| patients_waiting | persistence-v1 | prévision | 1152 |
| patients_waiting | weekly-naive-v1 | incomplete_valid_week | 1152 |
| patients_waiting | weekly-naive-v1 | missing_or_invalid_origin | 333 |
| patients_waiting | weekly-naive-v2 | missing_or_invalid_origin | 333 |
| patients_waiting | weekly-naive-v2 | missing_seasonal_reference | 591 |
| patients_waiting | weekly-naive-v2 | prévision | 561 |
