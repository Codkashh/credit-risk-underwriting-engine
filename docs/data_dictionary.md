# Phase 5: Warehouse Data Dictionary

## Layer Overview
| Schema | Role | Materialization | Key Responsibility |
|---|---|---|---|
| `raw` | Immutable landing zone | DuckDB Views over ZSTD Parquet | Exact mirror of Kaggle CSVs (58.5M rows, 4.82x compressed) |
| `staging` | Hygiene & standardization | DuckDB Views | Snake_case names, `DAYS_EMPLOYED=365243` quarantine, orphan `bureau_balance` filtering, DPD sign fix |
| `intermediate` | Grain-safe feature rollups | DuckDB Tables | Pre-aggregates 5 child tables (`bureau`, `prev_app`, `installments`, `POS_CASH`, `credit_card`) to `sk_id_curr` grain to prevent fan-out |
| `marts` | BI & ML Star Schema | DuckDB Tables + ZSTD Parquet (`data/marts/`) | Direct Power BI semantic layer + ML feature store + authentic SCD Type 2 history |

---

## Star Schema Marts (`data/marts/*.parquet`)

1. **`marts.fct_loan_applications`** *(Grain: 1 row per `sk_id_curr` = 307,511 rows)*
   * Central fact table combining application affordability, external bureau scores, bureau debt/DPD rollups, prior application refusal history, 13.6M-row installment repayment behavior (including last-12m late rate), POS DPD, and credit card utilization.
2. **`marts.fct_loan_applications_test`** *(Grain: 1 row per `sk_id_curr` = 48,744 rows)*
   * Identical feature schema for unseen scoring and Phase 9/10 PSI/CSI drift monitoring.
3. **`marts.dim_applicant_profile`** *(Grain: 1 row per `sk_id_curr` = 307,511 rows)*
   * Clean demographic & thin-file segmentation attributes (`age_band`, `credit_file_depth`, `is_days_employed_anomaly`, `education_type`, `income_type`, `region_rating_client`).
4. **`marts.dim_contract_type`** *(Grain: 1 row per contract type = 2 rows)*
   * Surrogate key lookup (`Cash loans`, `Revolving loans`).
5. **`marts.dim_credit_account_status_scd2`** *(Grain: 1 row per contract status period per `sk_id_prev`)*
   * **Authentic SCD Type 2** dimension built via `LAG()` + island-and-gaps windowing over 10M rows of `POS_CASH_balance`. Tracks exact `valid_from_month`, `valid_to_month`, `observed_months`, and `is_current` for every historical POS/cash loan state transition (`Active → Signed → Completed → Demand`).
6. **`marts.fct_installment_vintage_monthly`** *(Grain: `loan_tenure_month` × `current_loan_default_flag` = 72 rows)*
   * Pre-aggregated 36-month repayment vintage curve for fast Power BI rendering without loading 13.6M rows into Power BI RAM.
