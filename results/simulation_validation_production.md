# Simulation validation: production-driven slag model

**Simulation-based digital model prototype. No live plant link. Results reported as they came out.**

Generated 2026-12-08 23:40 by `scripts/simulation_validation_production.py` at commit `75128d0`. Rules: RESEARCH_NOTES Phase 5 step 5.9 (written before the code).

- BF slag generated = hot metal x k_BF; LD slag generated = crude steel x k_LD; k fitted on FY2019-20, FY2020-21, FY2021-22 only; routing shares as in `results/simulation_validation.md`.
- Production: EC compliance reports (`data/eccr_production_extracted.csv`), text extraction only. Slag: Form V (`data/kg.json`).
- Validated: FY2022-23, FY2023-24. **Not validated (no production printed): FY2024-25, FY2025-26.**
- 100,000 draws, seed 20261208, 90 % interval; normal primary, lognormal secondary. Baselines: naive = FY2021-22 tonnes; naive intensity = FY2021-22 k x production with FY2021-22 shares.

## Variant: BF FY2019-20 production = 10.80 Mt (Oct 2023-Mar 2024 report, PDF p16)

| Stream | k per calibration year (t slag / t product) | mean | s.d. |
|---|---|---|---|
| BF | 2019-20: 0.3848, 2020-21: 0.3945, 2021-22: 0.4018 | 0.3937 | 0.0085 |
| LD | 2019-20: 0.1671, 2020-21: 0.1611, 2021-22: 0.1577 | 0.1620 | 0.0048 |

Production used: BF FY2019-20: 10.80 Mt (Oct 2023-Mar 2024 report, PDF p16); BF FY2020-21: 9.87 Mt (Oct 2023-Mar 2024 report, PDF p16); BF FY2021-22: 10.83 Mt (Oct 2023-Mar 2024 report, PDF p16); BF FY2022-23: 11.06 Mt (Oct 2023-Mar 2024 report, PDF p16); BF FY2023-24: 10.96 Mt (Oct 2023-Mar 2024 report, PDF p16); LD FY2019-20: 10.20 Mt (Oct 2023-Mar 2024 report, PDF p16); LD FY2020-21: 9.34 Mt (Oct 2023-Mar 2024 report, PDF p16); LD FY2021-22: 10.24 Mt (Oct 2023-Mar 2024 report, PDF p16); LD FY2022-23: 10.64 Mt (Oct 2023-Mar 2024 report, PDF p16); LD FY2023-24: 10.70 Mt (Oct 2023-Mar 2024 report, PDF p16)

## Variant: BF FY2019-20 production = 10.77 Mt (Apr-Sep 2021 report, PDF p29)

| Stream | k per calibration year (t slag / t product) | mean | s.d. |
|---|---|---|---|
| BF | 2019-20: 0.3858, 2020-21: 0.3945, 2021-22: 0.4018 | 0.3940 | 0.0080 |
| LD | 2019-20: 0.1671, 2020-21: 0.1611, 2021-22: 0.1577 | 0.1620 | 0.0048 |

Production used: BF FY2019-20: 10.77 Mt (Apr-Sep 2021 report, PDF p29); BF FY2020-21: 9.87 Mt (Oct 2023-Mar 2024 report, PDF p16); BF FY2021-22: 10.83 Mt (Oct 2023-Mar 2024 report, PDF p16); BF FY2022-23: 11.06 Mt (Oct 2023-Mar 2024 report, PDF p16); BF FY2023-24: 10.96 Mt (Oct 2023-Mar 2024 report, PDF p16); LD FY2019-20: 10.20 Mt (Oct 2023-Mar 2024 report, PDF p16); LD FY2020-21: 9.34 Mt (Oct 2023-Mar 2024 report, PDF p16); LD FY2021-22: 10.24 Mt (Oct 2023-Mar 2024 report, PDF p16); LD FY2022-23: 10.64 Mt (Oct 2023-Mar 2024 report, PDF p16); LD FY2023-24: 10.70 Mt (Oct 2023-Mar 2024 report, PDF p16)

## Validation rows (tonnes)

| Variant | Stream | Period | Version | Measure | Printed | Normal median [90 % interval] | % err | inside | Lognormal median | % err | Naive | % err | Naive intensity | % err |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 | BF | 2022-23 | FY2022-23 statement (current-year column) | generated | 4,368,945 | 4,354,136 [4,199,466, 4,510,805] | -0.3 | yes | 4,353,452 | -0.4 | 4,351,309 | -0.4 | 4,443,719 | 1.7 |
| V1 | BF | 2022-23 | FY2022-23 statement (current-year column) | recycled | 10,106 | 7,587 [0, 18,979] | -24.9 | yes | 3,370 | -66.7 | 14,018 | 38.7 | 14,316 | 41.7 |
| V1 | BF | 2022-23 | FY2022-23 statement (current-year column) | sold | 4,423,258 | 4,349,850 [4,038,270, 4,671,236] | -1.7 | yes | 4,348,528 | -1.7 | 4,305,189 | -2.7 | 4,396,620 | -0.6 |
| V1 | BF | 2022-23 | FY2022-23 statement (current-year column) | unaccounted | -64,419 | -4,988 [-280,881, 270,803] | -92.3 | yes | -12,777 | -80.2 | 32,102 | -149.8 | 32,784 | -150.9 |
| V1 | LD | 2022-23 | FY2022-23 statement (current-year column) | generated | 1,640,534 | 1,723,243 [1,639,881, 1,807,681] | 5.0 | yes | 1,722,743 | 5.0 | 1,614,344 | -1.6 | 1,677,404 | 2.2 |
| V1 | LD | 2022-23 | FY2022-23 statement (current-year column) | recycled | 190,117 | 591,432 [249,892, 935,757] | 211.1 | no | 564,288 | 196.8 | 339,308 | 78.5 | 352,562 | 85.4 |
| V1 | LD | 2022-23 | FY2022-23 statement (current-year column) | sold | 1,631,726 | 1,335,704 [906,613, 1,771,918] | -18.1 | yes | 1,320,606 | -19.1 | 1,533,948 | -6.0 | 1,593,868 | -2.3 |
| V1 | LD | 2022-23 | FY2022-23 statement (current-year column) | unaccounted | -181,309 | -204,431 [-757,145, 341,756] | 12.8 | yes | -194,051 | 7.0 | -258,912 | 42.8 | -269,026 | 48.4 |
| V1 | BF | 2023-24 | FY2023-24 statement (current-year column) | generated | 4,000,570 | 4,314,768 [4,161,497, 4,470,020] | 7.9 | no | 4,314,090 | 7.8 | 4,351,309 | 8.8 | 4,403,541 | 10.1 |
| V1 | BF | 2023-24 | FY2023-24 statement (current-year column) | recycled | 8,036 | 7,518 [0, 18,807] | -6.4 | yes | 3,339 | -58.4 | 14,018 | 74.4 | 14,186 | 76.5 |
| V1 | BF | 2023-24 | FY2023-24 statement (current-year column) | sold | 4,427,276 | 4,310,520 [4,001,758, 4,629,000] | -2.6 | yes | 4,309,210 | -2.7 | 4,305,189 | -2.8 | 4,356,867 | -1.6 |
| V1 | BF | 2023-24 | FY2023-24 statement (current-year column) | unaccounted | -434,742 | -4,943 [-278,341, 268,355] | -98.9 | no | -12,662 | -97.1 | 32,102 | -107.4 | 32,487 | -107.5 |
| V1 | LD | 2023-24 | FY2023-24 statement (current-year column) | generated | 1,685,849 | 1,732,960 [1,649,128, 1,817,875] | 2.8 | yes | 1,732,458 | 2.8 | 1,614,344 | -4.2 | 1,686,863 | 0.1 |
| V1 | LD | 2023-24 | FY2023-24 statement (current-year column) | recycled | 152,592 | 594,767 [251,301, 941,034] | 289.8 | no | 567,470 | 271.9 | 339,308 | 122.4 | 354,550 | 132.4 |
| V1 | LD | 2023-24 | FY2023-24 statement (current-year column) | sold | 1,873,208 | 1,343,236 [911,726, 1,781,910] | -28.3 | no | 1,328,053 | -29.1 | 1,533,948 | -18.1 | 1,602,856 | -14.4 |
| V1 | LD | 2023-24 | FY2023-24 statement (current-year column) | unaccounted | -339,951 | -205,584 [-761,414, 343,683] | -39.5 | yes | -195,145 | -42.6 | -258,912 | -23.8 | -270,543 | -20.4 |
| V1 | BF | 2023-24 | FY2024-25 statement (previous-year column) | generated | 4,376,972 | 4,314,768 [4,161,497, 4,470,020] | -1.4 | yes | 4,314,090 | -1.4 | 4,351,309 | -0.6 | 4,403,541 | 0.6 |
| V1 | BF | 2023-24 | FY2024-25 statement (previous-year column) | recycled | 24,000 | 7,518 [0, 18,807] | -68.7 | no | 3,339 | -86.1 | 14,018 | -41.6 | 14,186 | -40.9 |
| V1 | BF | 2023-24 | FY2024-25 statement (previous-year column) | sold | 4,336,572 | 4,310,520 [4,001,758, 4,629,000] | -0.6 | yes | 4,309,210 | -0.6 | 4,305,189 | -0.7 | 4,356,867 | 0.5 |
| V1 | BF | 2023-24 | FY2024-25 statement (previous-year column) | unaccounted | 16,400 | -4,943 [-278,341, 268,355] | -130.1 | yes | -12,662 | -177.2 | 32,102 | 95.7 | 32,487 | 98.1 |
| V1 | LD | 2023-24 | FY2024-25 statement (previous-year column) | generated | 2,005,309 | 1,732,960 [1,649,128, 1,817,875] | -13.6 | no | 1,732,458 | -13.6 | 1,614,344 | -19.5 | 1,686,863 | -15.9 |
| V1 | LD | 2023-24 | FY2024-25 statement (previous-year column) | recycled | 153,466 | 594,767 [251,301, 941,034] | 287.6 | no | 567,470 | 269.8 | 339,308 | 121.1 | 354,550 | 131.0 |
| V1 | LD | 2023-24 | FY2024-25 statement (previous-year column) | sold | 1,880,147 | 1,343,236 [911,726, 1,781,910] | -28.6 | no | 1,328,053 | -29.4 | 1,533,948 | -18.4 | 1,602,856 | -14.7 |
| V1 | LD | 2023-24 | FY2024-25 statement (previous-year column) | unaccounted | -28,304 | -205,584 [-761,414, 343,683] | 626.3 | yes | -195,145 | 589.5 | -258,912 | 814.8 | -270,543 | 855.8 |
| V2 | BF | 2022-23 | FY2022-23 statement (current-year column) | generated | 4,368,945 | 4,358,082 [4,213,464, 4,504,569] | -0.2 | yes | 4,357,484 | -0.3 | 4,351,309 | -0.4 | 4,443,719 | 1.7 |
| V2 | BF | 2022-23 | FY2022-23 statement (current-year column) | recycled | 10,106 | 7,595 [0, 18,998] | -24.8 | yes | 3,374 | -66.6 | 14,018 | 38.7 | 14,316 | 41.7 |
| V2 | BF | 2022-23 | FY2022-23 statement (current-year column) | sold | 4,423,258 | 4,354,103 [4,046,247, 4,670,415] | -1.6 | yes | 4,352,802 | -1.6 | 4,305,189 | -2.7 | 4,396,620 | -0.6 |
| V2 | BF | 2022-23 | FY2022-23 statement (current-year column) | unaccounted | -64,419 | -4,989 [-281,062, 270,992] | -92.3 | yes | -12,794 | -80.1 | 32,102 | -149.8 | 32,784 | -150.9 |
| V2 | LD | 2022-23 | FY2022-23 statement (current-year column) | generated | 1,640,534 | 1,723,243 [1,639,881, 1,807,681] | 5.0 | yes | 1,722,743 | 5.0 | 1,614,344 | -1.6 | 1,677,404 | 2.2 |
| V2 | LD | 2022-23 | FY2022-23 statement (current-year column) | recycled | 190,117 | 591,432 [249,892, 935,757] | 211.1 | no | 564,288 | 196.8 | 339,308 | 78.5 | 352,562 | 85.4 |
| V2 | LD | 2022-23 | FY2022-23 statement (current-year column) | sold | 1,631,726 | 1,335,704 [906,613, 1,771,918] | -18.1 | yes | 1,320,606 | -19.1 | 1,533,948 | -6.0 | 1,593,868 | -2.3 |
| V2 | LD | 2022-23 | FY2022-23 statement (current-year column) | unaccounted | -181,309 | -204,431 [-757,145, 341,756] | 12.8 | yes | -194,051 | 7.0 | -258,912 | 42.8 | -269,026 | 48.4 |
| V2 | BF | 2023-24 | FY2023-24 statement (current-year column) | generated | 4,000,570 | 4,318,678 [4,175,367, 4,463,840] | 8.0 | no | 4,318,086 | 7.9 | 4,351,309 | 8.8 | 4,403,541 | 10.1 |
| V2 | BF | 2023-24 | FY2023-24 statement (current-year column) | recycled | 8,036 | 7,527 [0, 18,826] | -6.3 | yes | 3,343 | -58.4 | 14,018 | 74.4 | 14,186 | 76.5 |
| V2 | BF | 2023-24 | FY2023-24 statement (current-year column) | sold | 4,427,276 | 4,314,735 [4,009,662, 4,628,187] | -2.5 | yes | 4,313,446 | -2.6 | 4,305,189 | -2.8 | 4,356,867 | -1.6 |
| V2 | BF | 2023-24 | FY2023-24 statement (current-year column) | unaccounted | -434,742 | -4,943 [-278,521, 268,542] | -98.9 | no | -12,678 | -97.1 | 32,102 | -107.4 | 32,487 | -107.5 |
| V2 | LD | 2023-24 | FY2023-24 statement (current-year column) | generated | 1,685,849 | 1,732,960 [1,649,128, 1,817,875] | 2.8 | yes | 1,732,458 | 2.8 | 1,614,344 | -4.2 | 1,686,863 | 0.1 |
| V2 | LD | 2023-24 | FY2023-24 statement (current-year column) | recycled | 152,592 | 594,767 [251,301, 941,034] | 289.8 | no | 567,470 | 271.9 | 339,308 | 122.4 | 354,550 | 132.4 |
| V2 | LD | 2023-24 | FY2023-24 statement (current-year column) | sold | 1,873,208 | 1,343,236 [911,726, 1,781,910] | -28.3 | no | 1,328,053 | -29.1 | 1,533,948 | -18.1 | 1,602,856 | -14.4 |
| V2 | LD | 2023-24 | FY2023-24 statement (current-year column) | unaccounted | -339,951 | -205,584 [-761,414, 343,683] | -39.5 | yes | -195,145 | -42.6 | -258,912 | -23.8 | -270,543 | -20.4 |
| V2 | BF | 2023-24 | FY2024-25 statement (previous-year column) | generated | 4,376,972 | 4,318,678 [4,175,367, 4,463,840] | -1.3 | yes | 4,318,086 | -1.3 | 4,351,309 | -0.6 | 4,403,541 | 0.6 |
| V2 | BF | 2023-24 | FY2024-25 statement (previous-year column) | recycled | 24,000 | 7,527 [0, 18,826] | -68.6 | no | 3,343 | -86.1 | 14,018 | -41.6 | 14,186 | -40.9 |
| V2 | BF | 2023-24 | FY2024-25 statement (previous-year column) | sold | 4,336,572 | 4,314,735 [4,009,662, 4,628,187] | -0.5 | yes | 4,313,446 | -0.5 | 4,305,189 | -0.7 | 4,356,867 | 0.5 |
| V2 | BF | 2023-24 | FY2024-25 statement (previous-year column) | unaccounted | 16,400 | -4,943 [-278,521, 268,542] | -130.1 | yes | -12,678 | -177.3 | 32,102 | 95.7 | 32,487 | 98.1 |
| V2 | LD | 2023-24 | FY2024-25 statement (previous-year column) | generated | 2,005,309 | 1,732,960 [1,649,128, 1,817,875] | -13.6 | no | 1,732,458 | -13.6 | 1,614,344 | -19.5 | 1,686,863 | -15.9 |
| V2 | LD | 2023-24 | FY2024-25 statement (previous-year column) | recycled | 153,466 | 594,767 [251,301, 941,034] | 287.6 | no | 567,470 | 269.8 | 339,308 | 121.1 | 354,550 | 131.0 |
| V2 | LD | 2023-24 | FY2024-25 statement (previous-year column) | sold | 1,880,147 | 1,343,236 [911,726, 1,781,910] | -28.6 | no | 1,328,053 | -29.4 | 1,533,948 | -18.4 | 1,602,856 | -14.7 |
| V2 | LD | 2023-24 | FY2024-25 statement (previous-year column) | unaccounted | -28,304 | -205,584 [-761,414, 343,683] | 626.3 | yes | -195,145 | 589.5 | -258,912 | 814.8 | -270,543 | 855.8 |

Variants: V1 = BF FY2019-20 production = 10.80 Mt (Oct 2023-Mar 2024 report, PDF p16); V2 = BF FY2019-20 production = 10.77 Mt (Apr-Sep 2021 report, PDF p29)

## MAPE (generated alone; and generated + recycled + sold, printed zeros excluded)

| Variant | Row set | Stream | Normal: generated | Normal: all 3 | Lognormal: generated | Naive: generated | Naive: all 3 | Naive intensity: generated | Naive intensity: all 3 | Generated inside 90 % (normal) |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 | FY2023-24 from the FY2023-24 statement | BF | 4.1 % | 7.3 % | 4.1 % | 4.6 % | 21.3 % | 5.9 % | 22.0 % | 1/2 |
| V1 | FY2023-24 from the FY2023-24 statement | LD | 3.9 % | 92.5 % | 3.9 % | 2.9 % | 38.5 % | 1.2 % | 39.5 % | 2/2 |
| V1 | FY2023-24 from the FY2024-25 statement | BF | 0.9 % | 16.3 % | 0.9 % | 0.5 % | 14.1 % | 1.2 % | 14.3 % | 2/2 |
| V1 | FY2023-24 from the FY2024-25 statement | LD | 9.3 % | 94.0 % | 9.3 % | 10.5 % | 40.8 % | 9.1 % | 41.9 % | 1/2 |
| V2 | FY2023-24 from the FY2023-24 statement | BF | 4.1 % | 7.2 % | 4.1 % | 4.6 % | 21.3 % | 5.9 % | 22.0 % | 1/2 |
| V2 | FY2023-24 from the FY2023-24 statement | LD | 3.9 % | 92.5 % | 3.9 % | 2.9 % | 38.5 % | 1.2 % | 39.5 % | 2/2 |
| V2 | FY2023-24 from the FY2024-25 statement | BF | 0.8 % | 16.2 % | 0.8 % | 0.5 % | 14.1 % | 1.2 % | 14.3 % | 2/2 |
| V2 | FY2023-24 from the FY2024-25 statement | LD | 9.3 % | 94.0 % | 9.3 % | 10.5 % | 40.8 % | 9.1 % | 41.9 % | 1/2 |
