# Energy sub-model: held-out block only

**Data: UCI Steel Industry Energy Consumption (DAEWOO Steel, Gwangyang, South Korea; CC BY 4.0). A different plant from the slag data.**

- Rows after feature building: 34,944; training block 27,955 (2018-01-02 00:00:00 to 2018-10-20 04:30:00); held-out block 6,989 (2018-10-20 04:45:00 to 2018-12-31 23:45:00). Same 80/20 time cut as `train.py`.
- Saved model SHA-256 `cf45e8d1e49ac88fe7bbfae48e64f6a0c8a030a2f804d6c42a6d33db21e6ac67` (trained by `train.py` on the training block; not refitted here).
- Baselines fitted on the training block only. The held-out block is used once, for the errors below.

| Model | MAE (kWh) | RMSE (kWh) | MAE minus gradient boosting |
|---|---|---|---|
| Gradient boosting (saved model) | 4.184 | 8.655 | +0.000 |
| Persistence (lag1) | 5.482 | 12.357 | +1.298 |
| Calendar-only (train mean by weekday x 15-min slot) | 10.587 | 18.281 | +6.403 |
| Linear regression (fit on training block) | 6.679 | 11.755 | +2.495 |

Timestamps as parsed by `app/prep.py` (dayfirst; the 00:00 ordering question in the dataset is open, see notes).
