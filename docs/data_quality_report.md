# Phase 4: Automated Data Quality Report (Raw Layer)

**Summary:** `12 PASS` | `2 WARN (documented quirks)` | `0 FAIL` across `14` automated checks (DuckDB + Pandera).

| Check ID | Table / Scope | Rule | Result | Observed Metric | Action / Notes |
|---|---|---|---|---|---|
| `DQ-01` | `raw.application_train` | Pandera core schema contract (PK, TARGET, amounts, age 18-100, EXT_SOURCE 0-1) | **PASS** | 307,511 rows validated | All 10 core contract columns passed strict type & range checks |
| `DQ-02` | `raw.application_train` | Primary key `SK_ID_CURR` unique & not null | **PASS** | dups=0, nulls=0 | Checked across 307,511 rows |
| `DQ-03` | `raw.application_test` | Primary key `SK_ID_CURR` unique & not null | **PASS** | dups=0, nulls=0 | Checked across 48,744 rows |
| `DQ-04` | `raw.bureau` | Primary key `SK_ID_BUREAU` unique & not null | **PASS** | dups=0, nulls=0 | Checked across 1,716,428 rows |
| `DQ-05` | `raw.previous_application` | Primary key `SK_ID_PREV` unique & not null | **PASS** | dups=0, nulls=0 | Checked across 1,670,214 rows |
| `DQ-06` | `application_train vs test` | Zero SK_ID_CURR overlap between train and test | **PASS** | overlap=0 | Confirms no applicant ID leakage across train/test split |
| `DQ-07` | `raw.bureau_balance -> raw.bureau` | Foreign key `SK_ID_BUREAU` coverage | **WARN** | 43,041 / 817,395 orphan IDs (5.27%) | Real-world orphan bureau_balance keys documented; inner-join to bureau in staging/intermediate |
| `DQ-08` | `raw.bureau -> applications` | Foreign key `SK_ID_CURR` maps to train/test applications | **PASS** | orphans=0 / 305,811 distinct IDs | 100% applicant referential integrity verified |
| `DQ-09` | `raw.previous_application -> applications` | Foreign key `SK_ID_CURR` maps to train/test applications | **PASS** | orphans=0 / 338,857 distinct IDs | 100% applicant referential integrity verified |
| `DQ-10` | `raw.POS_CASH_balance -> applications` | Foreign key `SK_ID_CURR` maps to train/test applications | **PASS** | orphans=0 / 337,252 distinct IDs | 100% applicant referential integrity verified |
| `DQ-11` | `raw.credit_card_balance -> applications` | Foreign key `SK_ID_CURR` maps to train/test applications | **PASS** | orphans=0 / 103,558 distinct IDs | 100% applicant referential integrity verified |
| `DQ-12` | `raw.installments_payments -> applications` | Foreign key `SK_ID_CURR` maps to train/test applications | **PASS** | orphans=0 / 339,587 distinct IDs | 100% applicant referential integrity verified |
| `DQ-13` | `raw.application_train` | Detect `DAYS_EMPLOYED = 365243` sentinel placeholder | **WARN** | 55,374 rows (18.01%) | Quarantined in Phase 5 staging (`NULL` + `is_days_employed_anomaly` flag) |
| `DQ-14` | `raw.installments_payments` | No negative installment or payment amounts | **PASS** | negative_rows=0 | Verified across 13.6M repayment rows |
