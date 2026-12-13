# Phase 3: Raw Layer Schema & Data Quirks Report

Auto-generated from live DuckDB profiling after idempotent CSV → ZSTD Parquet ingestion.

## 1. Raw Warehouse Inventory & Compression Summary

| Table Name | Rows | Columns | Raw CSV (MB) | ZSTD Parquet (MB) | Compression |
|---|---:|---:|---:|---:|---:|
| `raw.bureau_balance` | 27,299,925 | 3 | 358.19 | 10.97 | 32.66x |
| `raw.installments_payments` | 13,605,401 | 8 | 689.62 | 238.40 | 2.89x |
| `raw.POS_CASH_balance` | 10,001,358 | 8 | 374.51 | 83.88 | 4.46x |
| `raw.credit_card_balance` | 3,840,312 | 23 | 404.91 | 97.95 | 4.13x |
| `raw.bureau` | 1,716,428 | 17 | 162.14 | 25.01 | 6.48x |
| `raw.previous_application` | 1,670,214 | 37 | 386.21 | 52.09 | 7.41x |
| `raw.application_train` | 307,511 | 122 | 158.44 | 19.50 | 8.13x |
| `raw.application_test` | 48,744 | 121 | 25.34 | 3.30 | 7.68x |
| **TOTAL** | **58,489,893** | — | **2,559.36** | **531.10** | **4.82x** |

## 2. Verified Data Quality Quirks & Staging Decisions

### `raw.application_train`
- **Target Class Imbalance:** `24,825` defaults out of `307,511` applications (**8.07%** default rate) → Accuracy is invalid; evaluate using PR-AUC, KS-Statistic, Brier Score, and ECL.
- **`DAYS_EMPLOYED = 365243` Sentinel:** `55,374` rows (**18.01%**) carry the `+365,243` (~1,000 years) placeholder, matching `55,374` rows with `ORGANIZATION_TYPE = 'XNA'` → Replace with `NULL` in staging and add `is_days_employed_anomaly` flag.
- **Gender `'XNA'`:** `4` rows → Standardize to `NULL` / `'Unknown'` in staging.
- **Missing `AMT_ANNUITY`:** `12` rows → Handle safely with `NULLIF` in affordability ratios.
- **External Bureau Scores Missingness (MNAR Signal):** `EXT_SOURCE_1` null = `173,378`, `EXT_SOURCE_2` null = `660`, `EXT_SOURCE_3` null = `60,965` → **Do NOT drop**; missingness indicates thin-file / new-to-credit borrowers.

### `raw.installments_payments`
- **Scale:** `13,605,401` historical repayment rows (one-to-many with `SK_ID_CURR` — must pre-aggregate before joining to prevent row explosion).
- **Missing Payment Dates/Amounts:** `DAYS_ENTRY_PAYMENT` null = `2,905`, `AMT_PAYMENT` null = `2,905`.
- **Sign Convention Check:** Both `DAYS_ENTRY_PAYMENT` and `DAYS_INSTALMENT` are negative offsets relative to current application date. `1,146,669` rows (**8.43%**) have `DAYS_ENTRY_PAYMENT > DAYS_INSTALMENT`, representing late installment payments.

### Relational Grain Warning
- All 6 historical tables (`bureau`, `bureau_balance`, `previous_application`, `POS_CASH_balance`, `credit_card_balance`, `installments_payments`) have **one-to-many** relationships with `SK_ID_CURR`. Joining any of them directly to `application_train` without pre-aggregation causes severe row fan-out.
