# Validation loader

`validation/loader.py` runs the slag-routing simulation validation on any CSV of slag figures, for example a plant's own records, with the same model, seed and report as `scripts/simulation_validation.py` (Form V data).

The model is a **simulation-based digital model prototype**: it has no live plant link. It fits the recycled and sold shares of each stream on the calibration periods and predicts the validation periods from their generated tonnes.

## Input columns

| Column | Required | Meaning | Example |
|---|---|---|---|
| `period` | yes | Year or period label. Calibration and validation periods are chosen on the command line. | `2022-23` |
| `stream` | yes | `<stream>:<measure>`, where measure is `generated`, `recycled` or `sold` | `BF:generated`, `LD:sold` |
| `tonnes` | yes | Quantity in tonnes, not negative | `4368945` |
| `source` | no | Where the figure comes from (document, page, system); copied into the report | `Form V FY2022-23 p109` |

- Each stream and period needs all three measures. Incomplete stream-periods are skipped and listed in the report.
- Each stream needs at least two calibration periods, so a spread can be estimated.
- Tonnes only. Convert other units before loading.

Example:

```
period,stream,tonnes,source
2021-22,BF:generated,4351309,Form V FY2021-22 p103
2021-22,BF:recycled,14018,Form V FY2021-22 p104
2021-22,BF:sold,4305189,Form V FY2021-22 p104
```

## Running it

```
.\venv\Scripts\python.exe -I validation\loader.py my_records.csv --label "Plant X slag records 2019-2026, from the ERP export of 2027-01-10" --out results\plant_x
```

Optional: `--calibration 2019-20,2020-21,2021-22` and `--validation 2022-23,2023-24,2024-25,2025-26` (these are the defaults). The two sets must not overlap. **Choose them before looking at results, and never move a period from validation to calibration after seeing the report.**

`--label` is required and is printed at the top of the report. Say exactly what the data is. For any test or made-up data, say so, e.g. "TEST FILE, not plant data".

## Output

`OUTDIR/simulation_validation.md` and `OUTDIR/simulation_validation.csv`. These contain the per-period simulated values with 90 % intervals, % error, whether the printed value is inside the interval, MAPE per stream and by measure, and two naive baselines (last calibration period's tonnes, and its shares).
