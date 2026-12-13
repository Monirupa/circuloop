Source: `results/consistency_evaluation.json` (SHA-256 `cc878455865f17f58e90129b010bdf4c8f012a13b3de78dd1830057820551978`)

# Record-consistency check: injected errors on the public Form V records

Tolerance 2.0 %; 11 of 16 rows already flagged on clean data. Rates are fractions (0 to 1) as stored. Limitations: Only clean rows can be targets; 11 of 16 rows are flagged on clean data and LD has no clean year. Clean rows have no flags on clean data by construction, so the false-alarm rate measures spill-over from injections into other rows, not the check's behaviour on truly correct records. Ground truth for the real records is unknown; 'clean' means 'passes the check', not 'correct'. The unit-plausibility threshold (UNIT_RATIO) was chosen after seeing the clean data's spread.

| error_type | trials | applicable | not_applicable | detected | detection_rate | detected_by_balance | detected_by_validators | false_alarm_row_checks | false_alarm_rows | false_alarm_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| doubled_recycled | 5 | 3 | 2 | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| unit_slip_x1000 | 15 | 13 | 2 | 13 | 1 | 13 | 13 | 52 | 0 | 0 |
| swapped_stream | 15 | 15 | 0 | 14 | 0.933 | 14 | 0 | 60 | 0 | 0 |
| double_count | 5 | 3 | 2 | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| user_types_combined | 35 | 31 | 4 | 27 | 0.871 | 27 | 13 | 124 | 0 | 0 |
| all_types_combined | 40 | 34 | 6 | 27 | 0.794 | 27 | 13 | 136 | 0 | 0 |
