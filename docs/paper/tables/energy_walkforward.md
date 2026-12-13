Source: `results/energy_walkforward.csv` (SHA-256 `279c3a4cc8d1f815bf0450ec267a0bee4c6e8a83664106a8155e5255b5f8933d`)
Source: `results/energy_walkforward.md` (SHA-256 `75d6b6c1ebba1cda38c8137d69880237906cae04ec7d2954f59d25fe24331f7d`)

# Energy forecast: walk-forward MAE (kWh) per fold; ordering B = 00:00 rows moved to the next day

UCI Steel Industry Energy Consumption (DAEWOO Steel, Korea, CC BY 4.0): a different plant from the slag data. Pivot of the MAE column only (RMSE and R squared are in the source). Ordering B is the 00:00 sensitivity described in energy_walkforward.md.

| ordering | fold | HistGradientBoosting | persistence (lag1) | seasonal naive (lag96) | linear regression | calendar-only |
|---|---|---|---|---|---|---|
| A | 1 | 4.985 | 5.995 | 14.976 | 7.317 | 13.099 |
| A | 2 | 4.549 | 6.075 | 14.73 | 7.388 | 13.468 |
| A | 3 | 3.531 | 4.479 | 11.961 | 5.703 | 12.334 |
| A | 4 | 5.247 | 7.271 | 17.738 | 8.161 | 10.565 |
| A | 5 | 3.567 | 4.489 | 13.778 | 5.855 | 11.021 |
| B | 1 | 4.955 | 5.99 | 14.968 | 7.28 | 13.094 |
| B | 2 | 4.507 | 6.073 | 14.73 | 7.358 | 13.47 |
| B | 3 | 3.519 | 4.476 | 11.964 | 5.681 | 12.339 |
| B | 4 | 5.188 | 7.176 | 17.735 | 8.067 | 10.561 |
| B | 5 | 3.5 | 4.464 | 13.778 | 5.818 | 11.021 |
