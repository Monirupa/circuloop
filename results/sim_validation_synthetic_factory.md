# SYNTHETIC — Held-out validation: synthetic_factory

**Simulation-based digital model prototype (not a digital twin: no live plant link). Results reported as they came out.**

**SYNTHETIC: every number below comes from invented data. No conclusion about model skill may be drawn from it.**

Generated 2026-12-12 16:40 by `scripts/sim_validate_upload.py` at commit `70ac610` from `data/samples/synthetic_factory.csv`.

- **Split rule (fixed in step 3a):** calibration = first max(3, ceil(0.4 n)) periods; validation = the rest; < 2 validation periods -> not validated. n = 5: calibration SYN-Y1, SYN-Y2, SYN-Y3; validation SYN-Y4, SYN-Y5. Status: **validated**.
- Validation periods were not used to fit or choose anything (assertion in `app/sim/engine.py`).
- Monte Carlo: 100,000 draws, seed 20261208; shares normal truncated at 0 (primary) and lognormal (secondary), both reported, neither chosen. Point = median; interval = 5th-95th percentile (90 %).
- Baselines: (1) last calibration tonnes carried forward; (2) last calibration shares x printed generated; (3) previous period's printed share x printed generated. Baseline (3) was suggested by the post-hoc Tata results (Phase 5 step 5.12), so on the Tata data it is not an independent baseline.
- Version sets: `single version`. Every set is reported; none is chosen.
- % error = (simulated - printed) / printed. Printed zeros and routes with no fact (not reported) are excluded from MAPE and coverage and counted. All simulated values are DERIVED from the inputs and an ASSUMED model form.

## Coverage of the catalogue process families

| Family | Status | Missing fields |
|---|---|---|
| bf_slag | complete | - |
| bof_slag | complete | - |
| dust_sludge | complete | - |
| mill_scale | complete | - |
| internal_scrap | complete | - |
| byproduct_gases | complete | - |
| waste_heat | complete | - |
| process_water | complete | - |
| refractory | complete | - |
| spent_chemicals | complete | - |

## Not modelled

- bf_slag:hot_metal: no destinations reported: routing not modelled (generation only)
- bof_slag:crude_steel: no destinations reported: routing not modelled (generation only)
- byproduct_gases:coke_oven_gas: no destinations reported: routing not modelled (generation only)
- byproduct_gases:ld_gas: no destinations reported: routing not modelled (generation only)
- waste_heat:recovered_power: no destinations reported: routing not modelled (generation only)

## MAPE per stream and measure

| Version set | Variant | Stream | Measure | Periods | MAPE normal | MAPE lognormal | Baseline 1 | Baseline 2 | Baseline 3 | Coverage normal | Coverage lognormal | Printed zeros excl. | Not reported excl. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| single version | production | bf_slag:bf_slag | all routes | 2 | 29.6 % | 46.3 % | 128.2 % | n/a % | n/a % | 4/4 | 4/4 | 0 | 0 |
| single version | production | bf_slag:bf_slag | generated | 2 | 8.5 % | 8.5 % | 3.5 % | n/a % | n/a % | 1/2 | 1/2 | 0 | 0 |
| single version | production | bf_slag:bf_slag | bf_slag_aggregate | 2 | 15.9 % | 59.6 % | 95.2 % | n/a % | n/a % | 2/2 | 2/2 | 0 | 0 |
| single version | production | bf_slag:bf_slag | bf_slag_granulation | 2 | 43.2 % | 33.1 % | 161.3 % | n/a % | n/a % | 2/2 | 2/2 | 0 | 0 |
| single version | production | bof_slag:ld_slag | all routes | 2 | 43.8 % | 41.8 % | 69.6 % | n/a % | n/a % | 4/4 | 4/4 | 0 | 0 |
| single version | production | bof_slag:ld_slag | generated | 2 | 6.7 % | 6.7 % | 5.2 % | n/a % | n/a % | 0/2 | 0/2 | 0 | 0 |
| single version | production | bof_slag:ld_slag | ld_slag_aggregate | 2 | 26.7 % | 33.9 % | 59.1 % | n/a % | n/a % | 2/2 | 2/2 | 0 | 0 |
| single version | production | bof_slag:ld_slag | ld_slag_metal_recovery | 2 | 60.9 % | 49.6 % | 80.2 % | n/a % | n/a % | 2/2 | 2/2 | 0 | 0 |
| single version | routing | bf_slag:bf_slag | all routes | 2 | 28.5 % | 49.9 % | 128.2 % | 124.0 % | 63.7 % | 4/4 | 4/4 | 0 | 0 |
| single version | routing | bf_slag:bf_slag | bf_slag_aggregate | 2 | 22.0 % | 62.6 % | 95.2 % | 95.3 % | 52.7 % | 2/2 | 2/2 | 0 | 0 |
| single version | routing | bf_slag:bf_slag | bf_slag_granulation | 2 | 35.0 % | 37.2 % | 161.3 % | 152.7 % | 74.8 % | 2/2 | 2/2 | 0 | 0 |
| single version | routing | bof_slag:ld_slag | all routes | 2 | 40.6 % | 38.8 % | 69.6 % | 73.1 % | 53.7 % | 4/4 | 4/4 | 0 | 0 |
| single version | routing | bof_slag:ld_slag | ld_slag_aggregate | 2 | 31.0 % | 37.9 % | 59.1 % | 56.8 % | 40.6 % | 2/2 | 2/2 | 0 | 0 |
| single version | routing | bof_slag:ld_slag | ld_slag_metal_recovery | 2 | 50.2 % | 39.7 % | 80.2 % | 89.5 % | 66.8 % | 2/2 | 2/2 | 0 | 0 |
| single version | routing | byproduct_gases:bf_gas | all routes | 2 | 98.7 % | 96.4 % | 77.5 % | 83.6 % | 113.9 % | 2/4 | 2/4 | 0 | 0 |
| single version | routing | byproduct_gases:bf_gas | gas_to_power | 2 | 158.2 % | 154.8 % | 106.1 % | 117.8 % | 137.5 % | 1/2 | 1/2 | 0 | 0 |
| single version | routing | byproduct_gases:bf_gas | gas_to_reheating | 2 | 39.1 % | 38.0 % | 48.8 % | 49.5 % | 90.2 % | 1/2 | 1/2 | 0 | 0 |
| single version | routing | dust_sludge:dust_sludge | all routes | 2 | 15.7 % | 49.1 % | 52.4 % | 51.9 % | 34.6 % | 4/4 | 4/4 | 0 | 0 |
| single version | routing | dust_sludge:dust_sludge | dust_to_pellet | 2 | 18.0 % | 63.8 % | 59.6 % | 58.1 % | 39.4 % | 2/2 | 2/2 | 0 | 0 |
| single version | routing | dust_sludge:dust_sludge | dust_to_sinter | 2 | 13.4 % | 34.3 % | 45.2 % | 45.7 % | 29.9 % | 2/2 | 2/2 | 0 | 0 |
| single version | routing | internal_scrap:internal_scrap | all routes | 2 | 1.3 % | 1.3 % | 9.1 % | 2.2 % | 1.4 % | 1/2 | 1/2 | 0 | 0 |
| single version | routing | internal_scrap:internal_scrap | scrap_to_bof | 2 | 1.3 % | 1.3 % | 9.1 % | 2.2 % | 1.4 % | 1/2 | 1/2 | 0 | 0 |
| single version | routing | mill_scale:mill_scale | all routes | 2 | 1.7 % | 1.7 % | 9.6 % | 1.7 % | 1.8 % | 1/2 | 1/2 | 0 | 0 |
| single version | routing | mill_scale:mill_scale | scale_to_sinter | 2 | 1.7 % | 1.7 % | 9.6 % | 1.7 % | 1.8 % | 1/2 | 1/2 | 0 | 0 |
| single version | routing | process_water:effluent | all routes | 2 | 0.5 % | 0.5 % | 6.4 % | 0.7 % | 0.6 % | 2/2 | 2/2 | 0 | 0 |
| single version | routing | process_water:effluent | water_recycle | 2 | 0.5 % | 0.5 % | 6.4 % | 0.7 % | 0.6 % | 2/2 | 2/2 | 0 | 0 |
| single version | routing | refractory:spent_refractory | all routes | 2 | 0.6 % | 0.6 % | 5.6 % | 1.7 % | 1.7 % | 2/2 | 2/2 | 0 | 0 |
| single version | routing | refractory:spent_refractory | refractory_reuse | 2 | 0.6 % | 0.6 % | 5.6 % | 1.7 % | 1.7 % | 2/2 | 2/2 | 0 | 0 |
| single version | routing | spent_chemicals:spent_chemicals | all routes | 2 | 64.7 % | 50.8 % | 70.7 % | 70.4 % | 68.2 % | 4/4 | 4/4 | 0 | 0 |
| single version | routing | spent_chemicals:spent_chemicals | acid_regeneration | 2 | 47.1 % | 33.9 % | 35.1 % | 37.8 % | 36.4 % | 2/2 | 2/2 | 0 | 0 |
| single version | routing | spent_chemicals:spent_chemicals | tar_to_coke | 2 | 82.3 % | 67.7 % | 106.2 % | 103.0 % | 99.9 % | 2/2 | 2/2 | 0 | 0 |
| single version | routing | waste_heat:waste_heat | all routes | 2 | 1.2 % | 1.2 % | 5.9 % | 2.1 % | 1.3 % | 2/2 | 2/2 | 0 | 0 |
| single version | routing | waste_heat:waste_heat | heat_to_power | 2 | 1.2 % | 1.2 % | 5.9 % | 2.1 % | 1.3 % | 2/2 | 2/2 | 0 | 0 |

## Validation rows (tonnes)

| Version set | Variant | Stream | Period | Measure | Printed | Normal median [90 %] | % err | inside | Lognormal median [90 %] | % err | inside | B1 % err | B2 % err | B3 % err |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| single version | routing | bf_slag:bf_slag | SYN-Y4 | bf_slag_aggregate | 24,838 | 20,417 [0, 53,946] | -17.8 | yes | 9,792 [475, 209,793] | -60.6 | yes | -94.9 | -95.1 | -95.1 |
| single version | routing | bf_slag:bf_slag | SYN-Y4 | bf_slag_granulation | 19,062 | 22,582 [0, 56,652] | 18.5 | yes | 10,508 [420, 265,057] | -44.9 | yes | 131.8 | 121.8 | 121.8 |
| single version | routing | bf_slag:bf_slag | SYN-Y4 | unaccounted | 167 | -412 [-46,701, 37,485] | -346.6 | yes | 8,373 [-416,012, 40,756] | 4,916.9 | yes | 255.8 | 240.5 | 240.5 |
| single version | production | bf_slag:bf_slag | SYN-Y4 | generated | 44,066 | 51,189 [45,298, 57,157] | 16.2 | no | 51,103 [45,437, 57,562] | 16.0 | no | 4.5 | n/a | n/a |
| single version | production | bf_slag:bf_slag | SYN-Y4 | bf_slag_aggregate | 24,838 | 23,644 [0, 62,725] | -4.8 | yes | 11,373 [539, 241,126] | -54.2 | yes | -94.9 | n/a | n/a |
| single version | production | bf_slag:bf_slag | SYN-Y4 | bf_slag_granulation | 19,062 | 26,113 [0, 66,004] | 37.0 | yes | 12,190 [495, 300,165] | -36.1 | yes | 131.8 | n/a | n/a |
| single version | production | bf_slag:bf_slag | SYN-Y4 | unaccounted | 167 | -414 [-54,402, 43,649] | -348.0 | yes | 9,758 [-478,764, 47,852] | 5,746.4 | yes | 255.8 | n/a | n/a |
| single version | routing | bf_slag:bf_slag | SYN-Y5 | bf_slag_aggregate | 28,191 | 20,801 [0, 54,961] | -26.2 | yes | 9,976 [484, 213,740] | -64.6 | yes | -95.5 | -95.6 | -10.2 |
| single version | routing | bf_slag:bf_slag | SYN-Y5 | bf_slag_granulation | 15,190 | 23,007 [0, 57,718] | 51.5 | yes | 10,706 [428, 270,044] | -29.5 | yes | 190.8 | 183.6 | 27.8 |
| single version | routing | bf_slag:bf_slag | SYN-Y5 | unaccounted | 1,514 | -419 [-47,579, 38,190] | -127.7 | yes | 8,531 [-423,839, 41,523] | 463.3 | yes | -60.8 | -61.8 | -88.8 |
| single version | production | bf_slag:bf_slag | SYN-Y5 | generated | 44,896 | 44,514 [39,391, 49,703] | -0.9 | yes | 44,439 [39,512, 50,056] | -1.0 | yes | 2.6 | n/a | n/a |
| single version | production | bf_slag:bf_slag | SYN-Y5 | bf_slag_aggregate | 28,191 | 20,561 [0, 54,546] | -27.1 | yes | 9,890 [469, 209,682] | -64.9 | yes | -95.5 | n/a | n/a |
| single version | production | bf_slag:bf_slag | SYN-Y5 | bf_slag_granulation | 15,190 | 22,708 [0, 57,397] | 49.5 | yes | 10,600 [430, 261,022] | -30.2 | yes | 190.8 | n/a | n/a |
| single version | production | bf_slag:bf_slag | SYN-Y5 | unaccounted | 1,514 | -360 [-47,308, 37,957] | -123.8 | yes | 8,485 [-416,332, 41,612] | 460.3 | yes | -60.8 | n/a | n/a |
| single version | routing | bof_slag:ld_slag | SYN-Y4 | ld_slag_aggregate | 21,329 | 13,347 [498, 26,362] | -37.4 | yes | 12,023 [4,957, 29,499] | -43.6 | yes | -62.1 | -60.8 | -60.8 |
| single version | routing | bof_slag:ld_slag | SYN-Y4 | ld_slag_metal_recovery | 12,326 | 20,733 [6,682, 34,825] | 68.2 | yes | 19,281 [8,536, 43,653] | 56.4 | yes | 105.2 | 112.3 | 112.3 |
| single version | routing | bof_slag:ld_slag | SYN-Y4 | unaccounted | 991 | 535 [-18,610, 18,851] | -46.0 | yes | 1,456 [-27,501, 16,662] | 46.9 | yes | -88.3 | -87.9 | -87.9 |
| single version | production | bof_slag:ld_slag | SYN-Y4 | generated | 34,646 | 38,278 [37,691, 38,873] | 10.5 | no | 38,277 [37,695, 38,876] | 10.5 | no | -3.3 | n/a | n/a |
| single version | production | bof_slag:ld_slag | SYN-Y4 | ld_slag_aggregate | 21,329 | 14,745 [471, 29,076] | -30.9 | yes | 13,283 [5,446, 32,491] | -37.7 | yes | -62.1 | n/a | n/a |
| single version | production | bof_slag:ld_slag | SYN-Y4 | ld_slag_metal_recovery | 12,326 | 22,909 [7,457, 38,360] | 85.9 | yes | 21,306 [9,470, 47,972] | 72.9 | yes | 105.2 | n/a | n/a |
| single version | production | bof_slag:ld_slag | SYN-Y4 | unaccounted | 991 | 575 [-20,591, 20,826] | -41.9 | yes | 1,610 [-30,175, 18,381] | 62.5 | yes | -88.3 | n/a | n/a |
| single version | routing | bof_slag:ld_slag | SYN-Y5 | ld_slag_aggregate | 18,404 | 13,870 [518, 27,394] | -24.6 | yes | 12,494 [5,151, 30,654] | -32.1 | yes | -56.1 | -52.8 | 20.4 |
| single version | routing | bof_slag:ld_slag | SYN-Y5 | ld_slag_metal_recovery | 16,304 | 21,545 [6,944, 36,189] | 32.1 | yes | 20,036 [8,871, 45,362] | 22.9 | yes | 55.1 | 66.7 | -21.4 |
| single version | routing | bof_slag:ld_slag | SYN-Y5 | unaccounted | 1,295 | 556 [-19,339, 19,589] | -57.1 | yes | 1,513 [-28,578, 17,315] | 16.8 | yes | -91.1 | -90.4 | -20.5 |
| single version | production | bof_slag:ld_slag | SYN-Y5 | generated | 36,003 | 37,035 [36,467, 37,610] | 2.9 | no | 37,034 [36,470, 37,613] | 2.9 | no | -7.0 | n/a | n/a |
| single version | production | bof_slag:ld_slag | SYN-Y5 | ld_slag_aggregate | 18,404 | 14,266 [456, 28,131] | -22.5 | yes | 12,852 [5,269, 31,436] | -30.2 | yes | -56.1 | n/a | n/a |
| single version | production | bof_slag:ld_slag | SYN-Y5 | ld_slag_metal_recovery | 16,304 | 22,165 [7,214, 37,114] | 35.9 | yes | 20,614 [9,163, 46,414] | 26.4 | yes | 55.1 | n/a | n/a |
| single version | production | bof_slag:ld_slag | SYN-Y5 | unaccounted | 1,295 | 557 [-19,922, 20,150] | -57.0 | yes | 1,558 [-29,194, 17,784] | 20.3 | yes | -91.1 | n/a | n/a |
| single version | routing | byproduct_gases:bf_gas | SYN-Y4 | gas_to_power | 31,129 | 123,452 [72,529, 175,032] | 296.6 | no | 120,762 [78,936, 185,767] | 287.9 | no | 169.2 | 195.2 | 195.2 |
| single version | routing | byproduct_gases:bf_gas | SYN-Y4 | gas_to_reheating | 205,367 | 108,852 [57,574, 160,277] | -47.0 | no | 105,685 [64,109, 174,473] | -48.5 | no | -38.8 | -32.9 | -32.9 |
| single version | routing | byproduct_gases:bf_gas | SYN-Y4 | unaccounted | 1,906 | 6,090 [-66,662, 78,185] | 219.5 | yes | 7,516 [-83,159, 72,036] | 294.4 | yes | 318.3 | 358.5 | 358.5 |
| single version | routing | byproduct_gases:bf_gas | SYN-Y5 | gas_to_power | 147,098 | 117,824 [69,223, 167,053] | -19.9 | yes | 115,257 [75,338, 177,299] | -21.6 | yes | -43.0 | -40.4 | -79.8 |
| single version | routing | byproduct_gases:bf_gas | SYN-Y5 | gas_to_reheating | 79,176 | 103,890 [54,950, 152,971] | 31.2 | yes | 100,867 [61,187, 166,520] | 27.4 | yes | 58.7 | 66.1 | 147.6 |
| single version | routing | byproduct_gases:bf_gas | SYN-Y5 | unaccounted | 1,260 | 5,812 [-63,624, 74,621] | 361.3 | yes | 7,173 [-79,368, 68,752] | 469.3 | yes | 532.7 | 561.9 | 44.4 |
| single version | routing | dust_sludge:dust_sludge | SYN-Y4 | dust_to_pellet | 47,362 | 59,219 [0, 144,424] | 25.0 | yes | 18,149 [205, 1,703,871] | -61.7 | yes | 70.9 | 67.5 | 67.5 |
| single version | routing | dust_sludge:dust_sludge | SYN-Y4 | dust_to_sinter | 71,082 | 58,248 [0, 144,960] | -18.1 | yes | 44,197 [9,972, 196,715] | -37.8 | yes | -47.5 | -48.6 | -48.6 |
| single version | routing | dust_sludge:dust_sludge | SYN-Y4 | unaccounted | 963 | -1,060 [-119,531, 97,657] | -210.1 | yes | 26,322 [-1,650,986, 101,420] | 2,634.2 | yes | 273.2 | 265.8 | 265.8 |
| single version | routing | dust_sludge:dust_sludge | SYN-Y5 | dust_to_pellet | 54,604 | 60,596 [0, 147,784] | 11.0 | yes | 18,571 [210, 1,743,511] | -66.0 | yes | 48.2 | 48.7 | -11.2 |
| single version | routing | dust_sludge:dust_sludge | SYN-Y5 | dust_to_sinter | 65,385 | 59,603 [0, 148,333] | -8.8 | yes | 45,225 [10,204, 201,292] | -30.8 | yes | -43.0 | -42.8 | 11.2 |
| single version | routing | dust_sludge:dust_sludge | SYN-Y5 | unaccounted | 2,195 | -1,085 [-122,312, 99,929] | -149.4 | yes | 26,934 [-1,689,396, 103,780] | 1,126.9 | yes | 63.7 | 64.1 | -55.1 |
| single version | routing | internal_scrap:internal_scrap | SYN-Y4 | scrap_to_bof | 549,680 | 541,426 [534,270, 548,674] | -1.5 | no | 541,414 [534,298, 548,718] | -1.5 | no | 15.6 | -2.4 | -2.4 |
| single version | routing | internal_scrap:internal_scrap | SYN-Y4 | unaccounted | 1,009 | 9,264 [2,016, 16,420] | 817.9 | no | 9,276 [1,972, 16,391] | 819.0 | no | 1,537.6 | 1,282.7 | 1,282.7 |
| single version | routing | internal_scrap:internal_scrap | SYN-Y5 | scrap_to_bof | 620,065 | 613,184 [605,080, 621,393] | -1.1 | yes | 613,171 [605,112, 621,443] | -1.1 | yes | 2.5 | -2.0 | 0.4 |
| single version | routing | internal_scrap:internal_scrap | SYN-Y5 | unaccounted | 3,611 | 10,492 [2,283, 18,596] | 190.6 | yes | 10,505 [2,233, 18,564] | 190.9 | yes | 357.7 | 337.7 | -68.3 |
| single version | routing | mill_scale:mill_scale | SYN-Y4 | scale_to_sinter | 15,096 | 15,082 [14,899, 15,268] | -0.1 | yes | 15,082 [14,900, 15,268] | -0.1 | yes | 11.3 | -0.4 | -0.4 |
| single version | routing | mill_scale:mill_scale | SYN-Y4 | unaccounted | 118 | 133 [-53, 316] | 12.3 | yes | 133 [-53, 315] | 12.5 | yes | 62.1 | 45.1 | 45.1 |
| single version | routing | mill_scale:mill_scale | SYN-Y5 | scale_to_sinter | 15,575 | 16,081 [15,885, 16,279] | 3.2 | no | 16,080 [15,886, 16,279] | 3.2 | no | 7.9 | 3.0 | 3.3 |
| single version | routing | mill_scale:mill_scale | SYN-Y5 | unaccounted | 647 | 142 [-56, 337] | -78.1 | no | 142 [-57, 336] | -78.1 | no | -70.4 | -71.7 | -80.5 |
| single version | routing | process_water:effluent | SYN-Y4 | water_recycle | 357,612 | 356,421 [353,407, 359,473] | -0.3 | yes | 356,417 [353,421, 359,478] | -0.3 | yes | -1.5 | 0.3 | 0.3 |
| single version | routing | process_water:effluent | SYN-Y4 | unaccounted | 10,033 | 11,224 [8,171, 14,237] | 11.9 | yes | 11,227 [8,166, 14,223] | 11.9 | yes | -10.7 | -9.2 | -9.2 |
| single version | routing | process_water:effluent | SYN-Y5 | water_recycle | 316,718 | 318,546 [315,853, 321,274] | 0.6 | yes | 318,544 [315,865, 321,279] | 0.6 | yes | 11.3 | 1.2 | 0.9 |
| single version | routing | process_water:effluent | SYN-Y5 | unaccounted | 11,859 | 10,031 [7,303, 12,724] | -15.4 | yes | 10,034 [7,298, 12,712] | -15.4 | yes | -24.5 | -31.3 | -24.4 |
| single version | routing | refractory:spent_refractory | SYN-Y4 | refractory_reuse | 48,721 | 49,036 [47,880, 50,206] | 0.6 | yes | 49,033 [47,894, 50,213] | 0.6 | yes | -5.8 | 2.3 | 2.3 |
| single version | routing | refractory:spent_refractory | SYN-Y4 | unaccounted | 1,519 | 1,204 [33, 2,360] | -20.8 | yes | 1,207 [27, 2,345] | -20.5 | yes | -75.5 | -73.4 | -73.4 |
| single version | routing | refractory:spent_refractory | SYN-Y5 | refractory_reuse | 48,584 | 48,339 [47,200, 49,493] | -0.5 | yes | 48,336 [47,214, 49,499] | -0.5 | yes | -5.5 | 1.1 | -1.1 |
| single version | routing | refractory:spent_refractory | SYN-Y5 | unaccounted | 942 | 1,187 [33, 2,326] | 26.0 | yes | 1,190 [27, 2,312] | 26.4 | yes | -60.5 | -57.7 | 59.0 |
| single version | routing | spent_chemicals:spent_chemicals | SYN-Y4 | acid_regeneration | 36,296 | 52,763 [0, 136,342] | 45.4 | yes | 37,936 [7,289, 201,706] | 4.5 | yes | -2.6 | -8.0 | -8.0 |
| single version | routing | spent_chemicals:spent_chemicals | SYN-Y4 | tar_to_coke | 102,650 | 85,409 [0, 171,128] | -16.8 | yes | 70,322 [17,405, 285,266] | -31.5 | yes | 8.0 | 2.1 | 2.1 |
| single version | routing | spent_chemicals:spent_chemicals | SYN-Y4 | unaccounted | 1,911 | 571 [-116,978, 103,060] | -70.1 | yes | 13,059 [-264,742, 98,605] | 583.5 | yes | 48.5 | 40.3 | 40.3 |
| single version | routing | spent_chemicals:spent_chemicals | SYN-Y5 | acid_regeneration | 108,972 | 55,736 [0, 144,024] | -48.9 | yes | 40,073 [7,699, 213,071] | -63.2 | yes | -67.6 | -67.6 | -64.8 |
| single version | routing | spent_chemicals:spent_chemicals | SYN-Y5 | tar_to_coke | 36,413 | 90,222 [0, 180,770] | 147.8 | yes | 74,284 [18,385, 301,338] | 104.0 | yes | 204.5 | 203.9 | 197.8 |
| single version | routing | spent_chemicals:spent_chemicals | SYN-Y5 | unaccounted | 3,408 | 603 [-123,569, 108,866] | -82.3 | yes | 13,794 [-279,658, 104,160] | 304.7 | yes | -16.7 | -16.9 | -40.8 |
| single version | routing | waste_heat:waste_heat | SYN-Y4 | heat_to_power | 7,796,882 | 7,740,982 [7,529,308, 7,955,392] | -0.7 | yes | 7,740,266 [7,532,420, 7,956,646] | -0.7 | yes | 10.1 | -1.5 | -1.5 |
| single version | routing | waste_heat:waste_heat | SYN-Y4 | unaccounted | 155,773 | 211,673 [-2,737, 423,347] | 35.9 | yes | 212,389 [-3,991, 420,236] | 36.3 | yes | 97.8 | 76.9 | 76.9 |
| single version | routing | waste_heat:waste_heat | SYN-Y5 | heat_to_power | 8,724,654 | 8,570,980 [8,336,609, 8,808,378] | -1.8 | yes | 8,570,187 [8,340,054, 8,809,767] | -1.8 | yes | -1.6 | -2.6 | -1.1 |
| single version | routing | waste_heat:waste_heat | SYN-Y5 | unaccounted | 80,695 | 234,369 [-3,030, 468,739] | 190.4 | yes | 235,162 [-4,419, 465,294] | 191.4 | yes | 281.8 | 278.0 | 113.7 |

Unaccounted rows (generated - routes) are listed but not in the MAPE: they can be 0 or change sign.

## Reading the results

These results are SYNTHETIC (invented data from scripts/make_sample_synthetic.py). They test the code path only; no conclusion about model skill may be drawn from them.

A model that is worse than a naive baseline has failed on that measure, whatever its interval coverage.
