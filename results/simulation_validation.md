# Simulation validation: slag routing (Form V)

**Simulation-based digital model prototype. No live plant link. Results reported as they came out.**

Generated 2026-12-08 23:04 by `scripts/simulation_validation.py` at commit `9a20547`.

- **Model:** simulation-based digital model prototype (no live plant link). Recycled and sold shares are simulated from the printed tonnes generated; generated itself is an input, not a prediction.
- **Calibration years:** FY2019-20, FY2020-21, FY2021-22. **Validation years:** FY2022-23, FY2023-24, FY2024-25, FY2025-26 (not used to fit or choose anything).
- **Data:** Tata Steel Jamshedpur Main Works Form V statements, via `data/kg.json` (each year's own statement; FY2019-20 from the FY2020-21 statement's previous-year column). FY2023-24 appears in both printed versions; neither is chosen.
- **Monte Carlo:** 100,000 draws, seed 20261208, normal (primary) and lognormal (secondary) share distributions, R and Q independent. Baselines: naive = FY2021-22 printed tonnes carried forward; naive (shares) = FY2021-22 shares x printed generated.
- **Evidence:** the 'source' column of the CSV says whether each year's figures were visually checked or are text-extraction only.
- All simulated values are DERIVED from the inputs and an ASSUMED model form.

## Fitted on calibration years

| Stream | Share | Calibration values | mean | s.d. |
|---|---|---|---|---|
| BF | recycled | 2019-20: 0.193 %, 2020-21: 0.007 %, 2021-22: 0.322 % | 0.174 % | 0.158 % |
| BF | sold | 2019-20: 96.647 %, 2020-21: 104.184 %, 2021-22: 98.940 % | 99.924 % | 3.863 % |
| LD | recycled | 2019-20: 44.408 %, 2020-21: 37.531 %, 2021-22: 21.018 % | 34.319 % | 12.021 % |
| LD | sold | 2019-20: 68.305 %, 2020-21: 69.268 %, 2021-22: 95.020 % | 77.531 % | 15.153 % |

## Validation rows (printed vs simulated; tonnes)

Point = median of 100,000 draws; interval = 5th-95th percentile. % error = (simulated - printed) / printed. 'inside' = printed value within the 90 % interval. n/a = printed value 0 (% error undefined).

| Stream | Period | Version | Measure | Printed | Normal median [90 % interval] | % err | inside | Lognormal median [90 % interval] | % err | inside | Naive (carried forward) | % err |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BF | 2022-23 | FY2022-23 statement (current-year column) | recycled | 10,106 | 7,616 [0, 19,079] | -24.6 | yes | 3,379 [118, 100,702] | -66.6 | yes | 14,018 | 38.7 |
| BF | 2022-23 | FY2022-23 statement (current-year column) | sold | 4,423,258 | 4,365,835 [4,087,904, 4,644,564] | -1.3 | yes | 4,363,677 [4,096,190, 4,649,475] | -1.3 | yes | 4,305,189 | -2.7 |
| BF | 2022-23 | FY2022-23 statement (current-year column) | unaccounted | -64,419 | -5,063 [-284,033, 273,439] | -92.1 | yes | -12,584 [-325,252, 260,762] | -80.5 | yes | 32,102 | -149.8 |
| LD | 2022-23 | FY2022-23 statement (current-year column) | recycled | 190,117 | 563,195 [240,334, 890,227] | 196.2 | no | 536,978 [282,450, 1,029,384] | 182.4 | no | 339,308 | 78.5 |
| LD | 2022-23 | FY2022-23 statement (current-year column) | sold | 1,631,726 | 1,272,248 [862,903, 1,682,766] | -22.0 | yes | 1,257,066 [924,409, 1,710,940] | -23.0 | yes | 1,533,948 | -6.0 |
| LD | 2022-23 | FY2022-23 statement (current-year column) | unaccounted | -181,309 | -194,986 [-720,088, 324,436] | 7.5 | yes | -185,789 [-825,292, 270,729] | 2.5 | yes | -258,912 | 42.8 |
| BF | 2023-24 | FY2023-24 statement (current-year column) | recycled | 8,036 | 6,974 [0, 17,471] | -13.2 | yes | 3,094 [108, 92,211] | -61.5 | yes | 14,018 | 74.4 |
| BF | 2023-24 | FY2023-24 statement (current-year column) | sold | 4,427,276 | 3,997,722 [3,743,225, 4,252,949] | -9.7 | no | 3,995,746 [3,750,813, 4,257,447] | -9.7 | no | 4,305,189 | -2.8 |
| BF | 2023-24 | FY2023-24 statement (current-year column) | unaccounted | -434,742 | -4,636 [-260,085, 250,383] | -98.9 | no | -11,523 [-297,828, 238,775] | -97.3 | no | 32,102 | -107.4 |
| LD | 2023-24 | FY2023-24 statement (current-year column) | recycled | 152,592 | 578,752 [246,973, 914,817] | 279.3 | no | 551,810 [290,251, 1,057,818] | 261.6 | no | 339,308 | 122.4 |
| LD | 2023-24 | FY2023-24 statement (current-year column) | sold | 1,873,208 | 1,307,390 [886,738, 1,729,248] | -30.2 | no | 1,291,789 [949,943, 1,758,200] | -31.0 | no | 1,533,948 | -18.1 |
| LD | 2023-24 | FY2023-24 statement (current-year column) | unaccounted | -339,951 | -200,372 [-739,979, 333,398] | -41.1 | yes | -190,920 [-848,088, 278,207] | -43.8 | yes | -258,912 | -23.8 |
| BF | 2023-24 | FY2024-25 statement (previous-year column) | recycled | 24,000 | 7,630 [0, 19,114] | -68.2 | no | 3,385 [119, 100,887] | -85.9 | yes | 14,018 | -41.6 |
| BF | 2023-24 | FY2024-25 statement (previous-year column) | sold | 4,336,572 | 4,373,856 [4,095,414, 4,653,097] | 0.9 | yes | 4,371,695 [4,103,716, 4,658,018] | 0.8 | yes | 4,305,189 | -0.7 |
| BF | 2023-24 | FY2024-25 statement (previous-year column) | unaccounted | 16,400 | -5,073 [-284,555, 273,941] | -130.9 | yes | -12,607 [-325,850, 261,241] | -176.9 | yes | 32,102 | 95.7 |
| LD | 2023-24 | FY2024-25 statement (previous-year column) | recycled | 153,466 | 688,422 [293,773, 1,088,171] | 348.6 | no | 656,376 [345,253, 1,258,269] | 327.7 | no | 339,308 | 121.1 |
| LD | 2023-24 | FY2024-25 statement (previous-year column) | sold | 1,880,147 | 1,555,134 [1,054,770, 2,056,932] | -17.3 | yes | 1,536,576 [1,129,953, 2,091,370] | -18.3 | yes | 1,533,948 | -18.4 |
| LD | 2023-24 | FY2024-25 statement (previous-year column) | unaccounted | -28,304 | -238,342 [-880,201, 396,575] | 742.1 | yes | -227,099 [-1,008,797, 330,925] | 702.4 | yes | -258,912 | 814.8 |
| BF | 2024-25 | FY2024-25 statement (current-year column) | recycled | 0 | 7,526 [0, 18,853] | n/a | yes | 3,339 [117, 99,509] | n/a | no | 14,018 | n/a |
| BF | 2024-25 | FY2024-25 statement (current-year column) | sold | 4,316,465 | 4,314,095 [4,039,457, 4,589,520] | -0.1 | yes | 4,311,963 [4,047,645, 4,594,374] | -0.1 | yes | 4,305,189 | -0.3 |
| BF | 2024-25 | FY2024-25 statement (current-year column) | unaccounted | 703 | -5,003 [-280,667, 270,198] | -811.7 | yes | -12,435 [-321,397, 257,671] | -1,868.8 | yes | 32,102 | 4,466.4 |
| LD | 2024-25 | FY2024-25 statement (current-year column) | recycled | 162,805 | 669,862 [285,853, 1,058,834] | 311.5 | no | 638,680 [335,945, 1,224,346] | 292.3 | no | 339,308 | 108.4 |
| LD | 2024-25 | FY2024-25 statement (current-year column) | sold | 1,744,303 | 1,513,207 [1,026,334, 2,001,477] | -13.2 | yes | 1,495,150 [1,099,489, 2,034,987] | -14.3 | yes | 1,533,948 | -12.1 |
| LD | 2024-25 | FY2024-25 statement (current-year column) | unaccounted | 44,138 | -231,916 [-856,471, 385,883] | -625.4 | yes | -220,976 [-981,600, 322,004] | -600.6 | yes | -258,912 | -686.6 |
| BF | 2025-26 | FY2025-26 statement (current-year column) | recycled | 0 | 7,023 [0, 17,593] | n/a | yes | 3,115 [109, 92,855] | n/a | no | 14,018 | n/a |
| BF | 2025-26 | FY2025-26 statement (current-year column) | sold | 3,951,318 | 4,025,644 [3,769,370, 4,282,654] | 1.9 | yes | 4,023,655 [3,777,010, 4,287,183] | 1.8 | yes | 4,305,189 | 9.0 |
| BF | 2025-26 | FY2025-26 statement (current-year column) | unaccounted | 77,194 | -4,669 [-261,901, 252,132] | -106.0 | yes | -11,603 [-299,908, 240,443] | -115.0 | yes | 32,102 | -58.4 |
| LD | 2025-26 | FY2025-26 statement (current-year column) | recycled | 136,770 | 566,931 [241,929, 896,133] | 314.5 | no | 540,540 [284,323, 1,036,213] | 295.2 | no | 339,308 | 148.1 |
| LD | 2025-26 | FY2025-26 statement (current-year column) | sold | 1,544,652 | 1,280,687 [868,627, 1,693,930] | -17.1 | yes | 1,265,405 [930,542, 1,722,290] | -18.1 | yes | 1,533,948 | -0.7 |
| LD | 2025-26 | FY2025-26 statement (current-year column) | unaccounted | -30,005 | -196,280 [-724,865, 326,588] | 554.1 | yes | -187,021 [-830,767, 272,525] | 523.3 | yes | -258,912 | 762.9 |

## Summary per stream (recycled and sold; unaccounted coverage shown separately)

| Row set | Stream | Years | MAPE normal | MAPE lognormal | MAPE naive | MAPE naive (shares) | Printed zeros excluded | Coverage normal | Coverage lognormal | Unaccounted coverage normal |
|---|---|---|---|---|---|---|---|---|---|---|
| FY2023-24 from the FY2023-24 statement | BF | 4 | 8.5 % | 23.5 % | 21.3 % | 19.1 % | 2 | 7/8 | 5/8 | 3/4 |
| FY2023-24 from the FY2023-24 statement | LD | 4 | 148.0 % | 139.7 % | 61.8 % | 68.3 % | 0 | 3/8 | 3/8 | 4/4 |
| FY2023-24 from the FY2024-25 statement | BF | 4 | 16.2 % | 26.1 % | 15.5 % | 14.1 % | 2 | 7/8 | 6/8 | 4/4 |
| FY2023-24 from the FY2024-25 statement | LD | 4 | 155.1 % | 146.4 % | 61.7 % | 71.9 % | 0 | 4/8 | 4/8 | 4/4 |

## MAPE by measure

| Row set | Stream | Measure | Normal | Lognormal | Naive | Naive (shares) |
|---|---|---|---|---|---|---|
| FY2023-24 from the FY2023-24 statement | BF | recycled | 18.9 % | 64.0 % | 56.6 % | 49.8 % |
| FY2023-24 from the FY2023-24 statement | BF | sold | 3.2 % | 3.3 % | 3.7 % | 3.7 % |
| FY2023-24 from the FY2023-24 statement | LD | recycled | 275.4 % | 257.9 % | 114.3 % | 129.8 % |
| FY2023-24 from the FY2023-24 statement | LD | sold | 20.6 % | 21.6 % | 9.2 % | 6.7 % |
| FY2023-24 from the FY2024-25 statement | BF | recycled | 46.4 % | 76.2 % | 40.2 % | 40.3 % |
| FY2023-24 from the FY2024-25 statement | BF | sold | 1.0 % | 1.0 % | 3.2 % | 1.1 % |
| FY2023-24 from the FY2024-25 statement | LD | recycled | 292.7 % | 274.4 % | 114.0 % | 140.4 % |
| FY2023-24 from the FY2024-25 statement | LD | sold | 17.4 % | 18.4 % | 9.3 % | 3.4 % |

Notes: the unaccounted remainder is not in the MAPE (it can be 0 or change sign, so % error is not meaningful); its intervals are wide, so its coverage says little. Coverage counts recycled and sold rows inside the 90 % interval.
