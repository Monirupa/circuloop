# Energy forecast: walk-forward evaluation (UCI DAEWOO Steel data)

Generated 2026-12-12 21:10 by `scripts/energy_walkforward.py` at commit `cebfe43`. Rules fixed before the run (RESEARCH_NOTES Phase 7 part 5, B1). Data: UCI Steel Industry Energy Consumption (DAEWOO Steel, Korea, CC BY 4.0) - a different plant from the Tata slag data. Seed 42. Test blocks chose nothing.

- Ordering A: `app.prep.load()` (34,944 rows). Ordering B: each 00:00 row moved to the next day (365 rows moved; 34,944 rows). Unused tail rows: A 2, B 2.
- Grid (8 points, chosen per fold on the last 20 % of the fold's training rows): [{'learning_rate': 0.05, 'max_iter': 200, 'max_leaf_nodes': 15}, {'learning_rate': 0.05, 'max_iter': 200, 'max_leaf_nodes': 31}, {'learning_rate': 0.05, 'max_iter': 400, 'max_leaf_nodes': 15}, {'learning_rate': 0.05, 'max_iter': 400, 'max_leaf_nodes': 31}, {'learning_rate': 0.1, 'max_iter': 200, 'max_leaf_nodes': 15}, {'learning_rate': 0.1, 'max_iter': 200, 'max_leaf_nodes': 31}, {'learning_rate': 0.1, 'max_iter': 400, 'max_leaf_nodes': 15}, {'learning_rate': 0.1, 'max_iter': 400, 'max_leaf_nodes': 31}]

## Fold table (MAE / RMSE in kWh per 15 min; R2)

| Ordering | Fold | Train rows | Test period | Chosen (lr, iter, leaves) | Model | MAE | RMSE | R2 |
|---|---|---|---|---|---|---|---|---|
| A | 1 | 13,977 | 2018-05-27 14:15:00 .. 2018-07-10 06:15:00 | 0.05, 400, 31 | HistGradientBoosting | 4.985 | 10.173 | 0.891 |
| A | 1 | 13,977 | 2018-05-27 14:15:00 .. 2018-07-10 06:15:00 | 0.05, 400, 31 | persistence (lag1) | 5.995 | 13.322 | 0.814 |
| A | 1 | 13,977 | 2018-05-27 14:15:00 .. 2018-07-10 06:15:00 | 0.05, 400, 31 | seasonal naive (lag96) | 14.976 | 27.750 | 0.191 |
| A | 1 | 13,977 | 2018-05-27 14:15:00 .. 2018-07-10 06:15:00 | 0.05, 400, 31 | linear regression | 7.317 | 12.606 | 0.833 |
| A | 1 | 13,977 | 2018-05-27 14:15:00 .. 2018-07-10 06:15:00 | 0.05, 400, 31 | calendar-only | 13.099 | 18.874 | 0.626 |
| A | 2 | 18,170 | 2018-07-10 06:30:00 .. 2018-08-22 22:30:00 | 0.1, 400, 15 | HistGradientBoosting | 4.549 | 9.413 | 0.914 |
| A | 2 | 18,170 | 2018-07-10 06:30:00 .. 2018-08-22 22:30:00 | 0.1, 400, 15 | persistence (lag1) | 6.075 | 13.538 | 0.821 |
| A | 2 | 18,170 | 2018-07-10 06:30:00 .. 2018-08-22 22:30:00 | 0.1, 400, 15 | seasonal naive (lag96) | 14.730 | 28.098 | 0.230 |
| A | 2 | 18,170 | 2018-07-10 06:30:00 .. 2018-08-22 22:30:00 | 0.1, 400, 15 | linear regression | 7.388 | 12.852 | 0.839 |
| A | 2 | 18,170 | 2018-07-10 06:30:00 .. 2018-08-22 22:30:00 | 0.1, 400, 15 | calendar-only | 13.468 | 21.095 | 0.566 |
| A | 3 | 22,363 | 2018-08-22 22:45:00 .. 2018-10-05 14:45:00 | 0.05, 400, 31 | HistGradientBoosting | 3.531 | 7.609 | 0.922 |
| A | 3 | 22,363 | 2018-08-22 22:45:00 .. 2018-10-05 14:45:00 | 0.05, 400, 31 | persistence (lag1) | 4.479 | 10.600 | 0.849 |
| A | 3 | 22,363 | 2018-08-22 22:45:00 .. 2018-10-05 14:45:00 | 0.05, 400, 31 | seasonal naive (lag96) | 11.961 | 23.595 | 0.252 |
| A | 3 | 22,363 | 2018-08-22 22:45:00 .. 2018-10-05 14:45:00 | 0.05, 400, 31 | linear regression | 5.703 | 10.106 | 0.863 |
| A | 3 | 22,363 | 2018-08-22 22:45:00 .. 2018-10-05 14:45:00 | 0.05, 400, 31 | calendar-only | 12.334 | 19.392 | 0.495 |
| A | 4 | 26,556 | 2018-10-05 15:00:00 .. 2018-11-18 07:00:00 | 0.05, 200, 31 | HistGradientBoosting | 5.247 | 10.580 | 0.904 |
| A | 4 | 26,556 | 2018-10-05 15:00:00 .. 2018-11-18 07:00:00 | 0.05, 200, 31 | persistence (lag1) | 7.271 | 14.986 | 0.808 |
| A | 4 | 26,556 | 2018-10-05 15:00:00 .. 2018-11-18 07:00:00 | 0.05, 200, 31 | seasonal naive (lag96) | 17.738 | 31.379 | 0.158 |
| A | 4 | 26,556 | 2018-10-05 15:00:00 .. 2018-11-18 07:00:00 | 0.05, 200, 31 | linear regression | 8.161 | 14.181 | 0.828 |
| A | 4 | 26,556 | 2018-10-05 15:00:00 .. 2018-11-18 07:00:00 | 0.05, 200, 31 | calendar-only | 10.565 | 18.131 | 0.719 |
| A | 5 | 30,749 | 2018-11-18 07:15:00 .. 2018-12-31 23:15:00 | 0.1, 200, 31 | HistGradientBoosting | 3.567 | 7.317 | 0.939 |
| A | 5 | 30,749 | 2018-11-18 07:15:00 .. 2018-12-31 23:15:00 | 0.1, 200, 31 | persistence (lag1) | 4.489 | 10.627 | 0.872 |
| A | 5 | 30,749 | 2018-11-18 07:15:00 .. 2018-12-31 23:15:00 | 0.1, 200, 31 | seasonal naive (lag96) | 13.778 | 26.088 | 0.226 |
| A | 5 | 30,749 | 2018-11-18 07:15:00 .. 2018-12-31 23:15:00 | 0.1, 200, 31 | linear regression | 5.855 | 10.213 | 0.881 |
| A | 5 | 30,749 | 2018-11-18 07:15:00 .. 2018-12-31 23:15:00 | 0.1, 200, 31 | calendar-only | 11.021 | 18.918 | 0.593 |
| B | 1 | 13,977 | 2018-05-27 14:30:00 .. 2018-07-10 06:30:00 | 0.05, 200, 31 | HistGradientBoosting | 4.955 | 10.065 | 0.894 |
| B | 1 | 13,977 | 2018-05-27 14:30:00 .. 2018-07-10 06:30:00 | 0.05, 200, 31 | persistence (lag1) | 5.990 | 13.322 | 0.814 |
| B | 1 | 13,977 | 2018-05-27 14:30:00 .. 2018-07-10 06:30:00 | 0.05, 200, 31 | seasonal naive (lag96) | 14.968 | 27.745 | 0.191 |
| B | 1 | 13,977 | 2018-05-27 14:30:00 .. 2018-07-10 06:30:00 | 0.05, 200, 31 | linear regression | 7.280 | 12.596 | 0.833 |
| B | 1 | 13,977 | 2018-05-27 14:30:00 .. 2018-07-10 06:30:00 | 0.05, 200, 31 | calendar-only | 13.094 | 18.872 | 0.626 |
| B | 2 | 18,170 | 2018-07-10 06:45:00 .. 2018-08-22 22:45:00 | 0.05, 200, 31 | HistGradientBoosting | 4.507 | 9.377 | 0.914 |
| B | 2 | 18,170 | 2018-07-10 06:45:00 .. 2018-08-22 22:45:00 | 0.05, 200, 31 | persistence (lag1) | 6.073 | 13.538 | 0.821 |
| B | 2 | 18,170 | 2018-07-10 06:45:00 .. 2018-08-22 22:45:00 | 0.05, 200, 31 | seasonal naive (lag96) | 14.730 | 28.098 | 0.230 |
| B | 2 | 18,170 | 2018-07-10 06:45:00 .. 2018-08-22 22:45:00 | 0.05, 200, 31 | linear regression | 7.358 | 12.844 | 0.839 |
| B | 2 | 18,170 | 2018-07-10 06:45:00 .. 2018-08-22 22:45:00 | 0.05, 200, 31 | calendar-only | 13.470 | 21.095 | 0.566 |
| B | 3 | 22,363 | 2018-08-22 23:00:00 .. 2018-10-05 15:00:00 | 0.05, 400, 31 | HistGradientBoosting | 3.519 | 7.595 | 0.922 |
| B | 3 | 22,363 | 2018-08-22 23:00:00 .. 2018-10-05 15:00:00 | 0.05, 400, 31 | persistence (lag1) | 4.476 | 10.602 | 0.849 |
| B | 3 | 22,363 | 2018-08-22 23:00:00 .. 2018-10-05 15:00:00 | 0.05, 400, 31 | seasonal naive (lag96) | 11.964 | 23.596 | 0.252 |
| B | 3 | 22,363 | 2018-08-22 23:00:00 .. 2018-10-05 15:00:00 | 0.05, 400, 31 | linear regression | 5.681 | 10.099 | 0.863 |
| B | 3 | 22,363 | 2018-08-22 23:00:00 .. 2018-10-05 15:00:00 | 0.05, 400, 31 | calendar-only | 12.339 | 19.397 | 0.494 |
| B | 4 | 26,556 | 2018-10-05 15:15:00 .. 2018-11-18 07:15:00 | 0.05, 400, 31 | HistGradientBoosting | 5.188 | 10.488 | 0.906 |
| B | 4 | 26,556 | 2018-10-05 15:15:00 .. 2018-11-18 07:15:00 | 0.05, 400, 31 | persistence (lag1) | 7.176 | 14.802 | 0.813 |
| B | 4 | 26,556 | 2018-10-05 15:15:00 .. 2018-11-18 07:15:00 | 0.05, 400, 31 | seasonal naive (lag96) | 17.735 | 31.379 | 0.158 |
| B | 4 | 26,556 | 2018-10-05 15:15:00 .. 2018-11-18 07:15:00 | 0.05, 400, 31 | linear regression | 8.067 | 14.012 | 0.832 |
| B | 4 | 26,556 | 2018-10-05 15:15:00 .. 2018-11-18 07:15:00 | 0.05, 400, 31 | calendar-only | 10.561 | 18.127 | 0.719 |
| B | 5 | 30,749 | 2018-11-18 07:30:00 .. 2018-12-31 23:30:00 | 0.05, 200, 31 | HistGradientBoosting | 3.500 | 7.347 | 0.939 |
| B | 5 | 30,749 | 2018-11-18 07:30:00 .. 2018-12-31 23:30:00 | 0.05, 200, 31 | persistence (lag1) | 4.464 | 10.610 | 0.872 |
| B | 5 | 30,749 | 2018-11-18 07:30:00 .. 2018-12-31 23:30:00 | 0.05, 200, 31 | seasonal naive (lag96) | 13.778 | 26.088 | 0.226 |
| B | 5 | 30,749 | 2018-11-18 07:30:00 .. 2018-12-31 23:30:00 | 0.05, 200, 31 | linear regression | 5.818 | 10.187 | 0.882 |
| B | 5 | 30,749 | 2018-11-18 07:30:00 .. 2018-12-31 23:30:00 | 0.05, 200, 31 | calendar-only | 11.021 | 18.918 | 0.593 |

## Mean and spread across the 5 folds

| Ordering | Model | MAE mean | MAE s.d. | MAE min | MAE max | RMSE mean | R2 mean | R2 min | R2 max |
|---|---|---|---|---|---|---|---|---|---|
| A | HistGradientBoosting | 4.376 | 0.795 | 3.531 | 5.247 | 9.018 | 0.914 | 0.891 | 0.939 |
| A | calendar-only | 12.098 | 1.269 | 10.565 | 13.468 | 19.282 | 0.600 | 0.495 | 0.719 |
| A | linear regression | 6.885 | 1.064 | 5.703 | 8.161 | 11.992 | 0.849 | 0.828 | 0.881 |
| A | persistence (lag1) | 5.662 | 1.188 | 4.479 | 7.271 | 12.615 | 0.833 | 0.808 | 0.872 |
| A | seasonal naive (lag96) | 14.637 | 2.100 | 11.961 | 17.738 | 27.382 | 0.211 | 0.158 | 0.252 |
| B | HistGradientBoosting | 4.334 | 0.791 | 3.500 | 5.188 | 8.974 | 0.915 | 0.894 | 0.939 |
| B | calendar-only | 12.097 | 1.271 | 10.561 | 13.470 | 19.282 | 0.600 | 0.494 | 0.719 |
| B | linear regression | 6.841 | 1.044 | 5.681 | 8.067 | 11.948 | 0.850 | 0.832 | 0.882 |
| B | persistence (lag1) | 5.636 | 1.163 | 4.464 | 7.176 | 12.575 | 0.834 | 0.813 | 0.872 |
| B | seasonal naive (lag96) | 14.635 | 2.098 | 11.964 | 17.735 | 27.381 | 0.211 | 0.158 | 0.252 |

## Anomaly flag rate (|error| > 2 x the fold model's inner-validation MAE)

| Ordering | Fold | Threshold (kWh) | Flags | Flag rate |
|---|---|---|---|---|
| A | 1 | 9.63 | 790 | 18.84 % |
| A | 2 | 9.65 | 700 | 16.69 % |
| A | 3 | 9.20 | 520 | 12.40 % |
| A | 4 | 7.87 | 928 | 22.13 % |
| A | 5 | 8.93 | 599 | 14.29 % |
| B | 1 | 9.48 | 818 | 19.51 % |
| B | 2 | 9.60 | 684 | 16.31 % |
| B | 3 | 9.11 | 544 | 12.97 % |
| B | 4 | 7.84 | 941 | 22.44 % |
| B | 5 | 8.75 | 608 | 14.50 % |

No labelled anomalies exist in this dataset, so no detection rate can be claimed; the flag rate only says how often the rule fires.

## Reading the results

- Ordering A: HistGradientBoosting mean MAE 4.376; best baseline persistence (lag1) 5.662. The model beats every baseline on mean MAE, by 22.7 % against the best one.
  - Fold-to-fold spread of the model's MAE: 3.531 to 5.247 kWh (s.d. 0.795).
- Ordering B: HistGradientBoosting mean MAE 4.334; best baseline persistence (lag1) 5.636. The model beats every baseline on mean MAE, by 23.1 % against the best one.
  - Fold-to-fold spread of the model's MAE: 3.500 to 5.188 kWh (s.d. 0.791).
- 00:00 sensitivity: model mean MAE A 4.376 vs B 4.334 (-1.0 %). The ranking of models is the same under A and B.
- These numbers describe one year of one plant's data replayed offline; nothing here is validated at a live plant.
