# Held-out validation: tata_formv_as_upload

**Simulation-based digital model prototype (not a digital twin: no live plant link). Results reported as they came out.**

Generated 2026-12-12 16:40 by `scripts/sim_validate_upload.py` at commit `70ac610` from `data/samples/tata_formv_as_upload.csv`.

- **Split rule (fixed in step 3a):** calibration = first max(3, ceil(0.4 n)) periods; validation = the rest; < 2 validation periods -> not validated. n = 7: calibration 2019-20, 2020-21, 2021-22; validation 2022-23, 2023-24, 2024-25, 2025-26. Status: **validated**.
- Validation periods were not used to fit or choose anything (assertion in `app/sim/engine.py`).
- Monte Carlo: 100,000 draws, seed 20261208; shares normal truncated at 0 (primary) and lognormal (secondary), both reported, neither chosen. Point = median; interval = 5th-95th percentile (90 %).
- Baselines: (1) last calibration tonnes carried forward; (2) last calibration shares x printed generated; (3) previous period's printed share x printed generated. Baseline (3) was suggested by the post-hoc Tata results (Phase 5 step 5.12), so on the Tata data it is not an independent baseline.
- Version sets: `2023-24 from Tata Steel Jamshedpur Form V FY2023-24`; `2023-24 from Tata Steel Jamshedpur Form V FY2024-25`. Every set is reported; none is chosen.
- % error = (simulated - printed) / printed. Printed zeros and routes with no fact (not reported) are excluded from MAPE and coverage and counted. All simulated values are DERIVED from the inputs and an ASSUMED model form.

## Coverage of the catalogue process families

| Family | Status | Missing fields |
|---|---|---|
| bf_slag | partial | hot_metal |
| bof_slag | partial | crude_steel |
| dust_sludge | none | dust_sludge |
| mill_scale | none | mill_scale |
| internal_scrap | none | internal_scrap |
| byproduct_gases | none | bf_gas, coke_oven_gas, ld_gas |
| waste_heat | none | waste_heat, recovered_power |
| process_water | none | process_water, effluent |
| refractory | none | spent_refractory |
| spent_chemicals | none | spent_chemicals |

## Not modelled

- dust_sludge: not modelled: data needed
- mill_scale: not modelled: data needed
- internal_scrap: not modelled: data needed
- byproduct_gases: not modelled: data needed
- waste_heat: not modelled: data needed
- process_water: not modelled: data needed
- refractory: not modelled: data needed
- spent_chemicals: not modelled: data needed

## MAPE per stream and measure

| Version set | Variant | Stream | Measure | Periods | MAPE normal | MAPE lognormal | Baseline 1 | Baseline 2 | Baseline 3 | Coverage normal | Coverage lognormal | Printed zeros excl. | Not reported excl. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | all routes | 4 | 8.5 % | 23.5 % | 21.3 % | 19.1 % | 13.0 % | 5/6 | 5/6 | 0 | 2 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | Use:Recycled | 4 | 18.9 % | 64.0 % | 56.6 % | 49.8 % | 27.2 % | 2/2 | 2/2 | 0 | 2 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | Use:Sold | 4 | 3.2 % | 3.3 % | 3.7 % | 3.7 % | 5.9 % | 3/4 | 3/4 | 0 | 0 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | all routes | 4 | 148.0 % | 139.7 % | 61.8 % | 68.3 % | 20.3 % | 3/8 | 3/8 | 0 | 0 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | Use:Recycled | 4 | 275.4 % | 257.9 % | 114.3 % | 129.8 % | 29.7 % | 0/4 | 0/4 | 0 | 0 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | Use:Sold | 4 | 20.6 % | 21.6 % | 9.2 % | 6.7 % | 10.9 % | 3/4 | 3/4 | 0 | 0 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | all routes | 4 | 16.2 % | 26.1 % | 15.5 % | 14.1 % | 17.4 % | 5/6 | 6/6 | 0 | 2 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | Use:Recycled | 4 | 46.4 % | 76.2 % | 40.2 % | 40.3 % | 48.5 % | 1/2 | 2/2 | 0 | 2 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | Use:Sold | 4 | 1.0 % | 1.0 % | 3.2 % | 1.1 % | 1.8 % | 4/4 | 4/4 | 0 | 0 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | all routes | 4 | 155.1 % | 146.4 % | 61.7 % | 71.9 % | 20.2 % | 4/8 | 4/8 | 0 | 0 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | Use:Recycled | 4 | 292.7 % | 274.4 % | 114.0 % | 140.4 % | 35.5 % | 0/4 | 0/4 | 0 | 0 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | Use:Sold | 4 | 17.4 % | 18.4 % | 9.3 % | 3.4 % | 5.0 % | 4/4 | 4/4 | 0 | 0 |

## Validation rows (tonnes)

| Version set | Variant | Stream | Period | Measure | Printed | Normal median [90 %] | % err | inside | Lognormal median [90 %] | % err | inside | B1 % err | B2 % err | B3 % err |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | 2022-23 | Use:Recycled | 10,106 | 7,616 [0, 19,079] | -24.6 | yes | 3,379 [118, 100,702] | -66.6 | yes | 38.7 | 39.3 | 39.3 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | 2022-23 | Use:Sold | 4,423,258 | 4,365,835 [4,087,904, 4,644,564] | -1.3 | yes | 4,363,677 [4,096,190, 4,649,475] | -1.3 | yes | -2.7 | -2.3 | -2.3 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | 2022-23 | unaccounted | -64,419 | -5,063 [-284,033, 273,439] | -92.1 | yes | -12,584 [-325,252, 260,762] | -80.5 | yes | -149.8 | -150.0 | -150.0 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | 2023-24 | Use:Recycled | 8,036 | 6,974 [0, 17,471] | -13.2 | yes | 3,094 [108, 92,211] | -61.5 | yes | 74.4 | 60.4 | 15.2 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | 2023-24 | Use:Sold | 4,427,276 | 3,997,722 [3,743,225, 4,252,949] | -9.7 | no | 3,995,746 [3,750,813, 4,257,447] | -9.7 | no | -2.8 | -10.6 | -8.5 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | 2023-24 | unaccounted | -434,742 | -4,636 [-260,085, 250,383] | -98.9 | no | -11,523 [-297,828, 238,775] | -97.3 | no | -107.4 | -106.8 | -86.4 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | 2024-25 | Use:Recycled | not reported | 7,526 [0, 18,853] | n/a | n/a | 3,339 [117, 99,509] | n/a | n/a | n/a | n/a | n/a |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | 2024-25 | Use:Sold | 4,316,465 | 4,314,095 [4,039,457, 4,589,520] | -0.1 | yes | 4,311,963 [4,047,645, 4,594,374] | -0.1 | yes | -0.3 | -1.0 | 10.7 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | 2024-25 | unaccounted | 703 | -5,003 [-280,667, 270,198] | -811.7 | yes | -12,435 [-321,397, 257,671] | -1,868.8 | yes | 4,466.4 | 4,430.6 | -66,835.0 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | 2025-26 | Use:Recycled | not reported | 7,023 [0, 17,593] | n/a | n/a | 3,115 [109, 92,855] | n/a | n/a | n/a | n/a | n/a |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | 2025-26 | Use:Sold | 3,951,318 | 4,025,644 [3,769,370, 4,282,654] | 1.9 | yes | 4,023,655 [3,777,010, 4,287,183] | 1.8 | yes | 9.0 | 0.9 | 1.9 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bf_slag:bf_slag | 2025-26 | unaccounted | 77,194 | -4,669 [-261,901, 252,132] | -106.0 | yes | -11,603 [-299,908, 240,443] | -115.0 | yes | -58.4 | -61.5 | -99.2 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | 2022-23 | Use:Recycled | 190,117 | 563,195 [240,334, 890,227] | 196.2 | no | 536,978 [282,450, 1,029,384] | 182.4 | no | 78.5 | 81.4 | 81.4 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | 2022-23 | Use:Sold | 1,631,726 | 1,272,248 [862,903, 1,682,766] | -22.0 | yes | 1,257,066 [924,409, 1,710,940] | -23.0 | yes | -6.0 | -4.5 | -4.5 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | 2022-23 | unaccounted | -181,309 | -194,986 [-720,088, 324,436] | 7.5 | yes | -185,789 [-825,292, 270,729] | 2.5 | yes | 42.8 | 45.1 | 45.1 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | 2023-24 | Use:Recycled | 152,592 | 578,752 [246,973, 914,817] | 279.3 | no | 551,810 [290,251, 1,057,818] | 261.6 | no | 122.4 | 132.2 | 28.0 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | 2023-24 | Use:Sold | 1,873,208 | 1,307,390 [886,738, 1,729,248] | -30.2 | no | 1,291,789 [949,943, 1,758,200] | -31.0 | no | -18.1 | -14.5 | -10.5 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | 2023-24 | unaccounted | -339,951 | -200,372 [-739,979, 333,398] | -41.1 | yes | -190,920 [-848,088, 278,207] | -43.8 | yes | -23.8 | -20.5 | -45.2 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | 2024-25 | Use:Recycled | 162,805 | 669,862 [285,853, 1,058,834] | 311.5 | no | 638,680 [335,945, 1,224,346] | 292.3 | no | 108.4 | 151.9 | 8.5 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | 2024-25 | Use:Sold | 1,744,303 | 1,513,207 [1,026,334, 2,001,477] | -13.2 | yes | 1,495,150 [1,099,489, 2,034,987] | -14.3 | yes | -12.1 | 6.3 | 24.3 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | 2024-25 | unaccounted | 44,138 | -231,916 [-856,471, 385,883] | -625.4 | yes | -220,976 [-981,600, 322,004] | -600.6 | yes | -686.6 | -809.0 | -991.5 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | 2025-26 | Use:Recycled | 136,770 | 566,931 [241,929, 896,133] | 314.5 | no | 540,540 [284,323, 1,036,213] | 295.2 | no | 148.1 | 153.8 | 0.7 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | 2025-26 | Use:Sold | 1,544,652 | 1,280,687 [868,627, 1,693,930] | -17.1 | yes | 1,265,405 [930,542, 1,722,290] | -18.1 | yes | -0.7 | 1.6 | -4.4 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2023-24 | routing | bof_slag:ld_slag | 2025-26 | unaccounted | -30,005 | -196,280 [-724,865, 326,588] | 554.1 | yes | -187,021 [-830,767, 272,525] | 523.3 | yes | 762.9 | 782.7 | -224.5 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | 2022-23 | Use:Recycled | 10,106 | 7,616 [0, 19,079] | -24.6 | yes | 3,379 [118, 100,702] | -66.6 | yes | 38.7 | 39.3 | 39.3 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | 2022-23 | Use:Sold | 4,423,258 | 4,365,835 [4,087,904, 4,644,564] | -1.3 | yes | 4,363,677 [4,096,190, 4,649,475] | -1.3 | yes | -2.7 | -2.3 | -2.3 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | 2022-23 | unaccounted | -64,419 | -5,063 [-284,033, 273,439] | -92.1 | yes | -12,584 [-325,252, 260,762] | -80.5 | yes | -149.8 | -150.0 | -150.0 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | 2023-24 | Use:Recycled | 24,000 | 7,630 [0, 19,114] | -68.2 | no | 3,385 [119, 100,887] | -85.9 | yes | -41.6 | -41.2 | -57.8 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | 2023-24 | Use:Sold | 4,336,572 | 4,373,856 [4,095,414, 4,653,097] | 0.9 | yes | 4,371,695 [4,103,716, 4,658,018] | 0.8 | yes | -0.7 | -0.1 | 2.2 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | 2023-24 | unaccounted | 16,400 | -5,073 [-284,555, 273,941] | -130.9 | yes | -12,607 [-325,850, 261,241] | -176.9 | yes | 95.7 | 96.9 | -493.5 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | 2024-25 | Use:Recycled | not reported | 7,526 [0, 18,853] | n/a | n/a | 3,339 [117, 99,509] | n/a | n/a | n/a | n/a | n/a |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | 2024-25 | Use:Sold | 4,316,465 | 4,314,095 [4,039,457, 4,589,520] | -0.1 | yes | 4,311,963 [4,047,645, 4,594,374] | -0.1 | yes | -0.3 | -1.0 | -0.9 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | 2024-25 | unaccounted | 703 | -5,003 [-280,667, 270,198] | -811.7 | yes | -12,435 [-321,397, 257,671] | -1,868.8 | yes | 4,466.4 | 4,430.6 | 2,201.0 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | 2025-26 | Use:Recycled | not reported | 7,023 [0, 17,593] | n/a | n/a | 3,115 [109, 92,855] | n/a | n/a | n/a | n/a | n/a |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | 2025-26 | Use:Sold | 3,951,318 | 4,025,644 [3,769,370, 4,282,654] | 1.9 | yes | 4,023,655 [3,777,010, 4,287,183] | 1.8 | yes | 9.0 | 0.9 | 1.9 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bf_slag:bf_slag | 2025-26 | unaccounted | 77,194 | -4,669 [-261,901, 252,132] | -106.0 | yes | -11,603 [-299,908, 240,443] | -115.0 | yes | -58.4 | -61.5 | -99.2 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | 2022-23 | Use:Recycled | 190,117 | 563,195 [240,334, 890,227] | 196.2 | no | 536,978 [282,450, 1,029,384] | 182.4 | no | 78.5 | 81.4 | 81.4 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | 2022-23 | Use:Sold | 1,631,726 | 1,272,248 [862,903, 1,682,766] | -22.0 | yes | 1,257,066 [924,409, 1,710,940] | -23.0 | yes | -6.0 | -4.5 | -4.5 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | 2022-23 | unaccounted | -181,309 | -194,986 [-720,088, 324,436] | 7.5 | yes | -185,789 [-825,292, 270,729] | 2.5 | yes | 42.8 | 45.1 | 45.1 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | 2023-24 | Use:Recycled | 153,466 | 688,422 [293,773, 1,088,171] | 348.6 | no | 656,376 [345,253, 1,258,269] | 327.7 | no | 121.1 | 174.6 | 51.4 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | 2023-24 | Use:Sold | 1,880,147 | 1,555,134 [1,054,770, 2,056,932] | -17.3 | yes | 1,536,576 [1,129,953, 2,091,370] | -18.3 | yes | -18.4 | 1.3 | 6.1 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | 2023-24 | unaccounted | -28,304 | -238,342 [-880,201, 396,575] | 742.1 | yes | -227,099 [-1,008,797, 330,925] | 702.4 | yes | 814.8 | 1,036.3 | 683.0 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | 2024-25 | Use:Recycled | 162,805 | 669,862 [285,853, 1,058,834] | 311.5 | no | 638,680 [335,945, 1,224,346] | 292.3 | no | 108.4 | 151.9 | -8.3 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | 2024-25 | Use:Sold | 1,744,303 | 1,513,207 [1,026,334, 2,001,477] | -13.2 | yes | 1,495,150 [1,099,489, 2,034,987] | -14.3 | yes | -12.1 | 6.3 | 4.9 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | 2024-25 | unaccounted | 44,138 | -231,916 [-856,471, 385,883] | -625.4 | yes | -220,976 [-981,600, 322,004] | -600.6 | yes | -686.6 | -809.0 | -162.4 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | 2025-26 | Use:Recycled | 136,770 | 566,931 [241,929, 896,133] | 314.5 | no | 540,540 [284,323, 1,036,213] | 295.2 | no | 148.1 | 153.8 | 0.7 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | 2025-26 | Use:Sold | 1,544,652 | 1,280,687 [868,627, 1,693,930] | -17.1 | yes | 1,265,405 [930,542, 1,722,290] | -18.1 | yes | -0.7 | 1.6 | -4.4 |
| 2023-24 from Tata Steel Jamshedpur Form V FY2024-25 | routing | bof_slag:ld_slag | 2025-26 | unaccounted | -30,005 | -196,280 [-724,865, 326,588] | 554.1 | yes | -187,021 [-830,767, 272,525] | 523.3 | yes | 762.9 | 782.7 | -224.5 |

Unaccounted rows (generated - routes) are listed but not in the MAPE: they can be 0 or change sign.

## Reading the results

- bf_slag:bf_slag / all routes (routing, 2023-24 from Tata Steel Jamshedpur Form V FY2023-24): MAPE normal 8.5 %, lognormal 23.5 %; not worse than any baseline; coverage 5/6 (normal), 5/6 (lognormal).
- bf_slag:bf_slag / Use:Recycled (routing, 2023-24 from Tata Steel Jamshedpur Form V FY2023-24): MAPE normal 18.9 %, lognormal 64.0 %; not worse than any baseline; coverage 2/2 (normal), 2/2 (lognormal).
- bf_slag:bf_slag / Use:Sold (routing, 2023-24 from Tata Steel Jamshedpur Form V FY2023-24): MAPE normal 3.2 %, lognormal 3.3 %; not worse than any baseline; coverage 3/4 (normal), 3/4 (lognormal).
- bof_slag:ld_slag / all routes (routing, 2023-24 from Tata Steel Jamshedpur Form V FY2023-24): MAPE normal 148.0 %, lognormal 139.7 %; **worse than baseline(s) b1, b2, b3**; coverage 3/8 (normal), 3/8 (lognormal).
- bof_slag:ld_slag / Use:Recycled (routing, 2023-24 from Tata Steel Jamshedpur Form V FY2023-24): MAPE normal 275.4 %, lognormal 257.9 %; **worse than baseline(s) b1, b2, b3**; coverage 0/4 (normal), 0/4 (lognormal).
- bof_slag:ld_slag / Use:Sold (routing, 2023-24 from Tata Steel Jamshedpur Form V FY2023-24): MAPE normal 20.6 %, lognormal 21.6 %; **worse than baseline(s) b1, b2, b3**; coverage 3/4 (normal), 3/4 (lognormal).
- bf_slag:bf_slag / all routes (routing, 2023-24 from Tata Steel Jamshedpur Form V FY2024-25): MAPE normal 16.2 %, lognormal 26.1 %; **worse than baseline(s) b1, b2**; coverage 5/6 (normal), 6/6 (lognormal).
- bf_slag:bf_slag / Use:Recycled (routing, 2023-24 from Tata Steel Jamshedpur Form V FY2024-25): MAPE normal 46.4 %, lognormal 76.2 %; **worse than baseline(s) b1, b2**; coverage 1/2 (normal), 2/2 (lognormal).
- bf_slag:bf_slag / Use:Sold (routing, 2023-24 from Tata Steel Jamshedpur Form V FY2024-25): MAPE normal 1.0 %, lognormal 1.0 %; not worse than any baseline; coverage 4/4 (normal), 4/4 (lognormal).
- bof_slag:ld_slag / all routes (routing, 2023-24 from Tata Steel Jamshedpur Form V FY2024-25): MAPE normal 155.1 %, lognormal 146.4 %; **worse than baseline(s) b1, b2, b3**; coverage 4/8 (normal), 4/8 (lognormal).
- bof_slag:ld_slag / Use:Recycled (routing, 2023-24 from Tata Steel Jamshedpur Form V FY2024-25): MAPE normal 292.7 %, lognormal 274.4 %; **worse than baseline(s) b1, b2, b3**; coverage 0/4 (normal), 0/4 (lognormal).
- bof_slag:ld_slag / Use:Sold (routing, 2023-24 from Tata Steel Jamshedpur Form V FY2024-25): MAPE normal 17.4 %, lognormal 18.4 %; **worse than baseline(s) b1, b2, b3**; coverage 4/4 (normal), 4/4 (lognormal).

A model that is worse than a naive baseline has failed on that measure, whatever its interval coverage.
