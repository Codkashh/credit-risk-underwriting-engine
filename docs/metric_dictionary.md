# Phase 1: Metric Dictionary — Credit Risk & Underwriting Warehouse

This dictionary is the single source of truth across **DuckDB SQL marts**, **Python statistical/ML scripts**, and **Power BI DAX measures**. Every metric is tied to a strict grain and known data-quality caveat.

---

## 1. Core Business & Financial Risk Metrics

| Metric Name | Business Definition | Exact Formula | Grain | Source Table(s) | Owner | Known Caveat / Quirk |
|---|---|---|---|---|---|---|
| **Application Volume** | Total count of unique loan applications submitted | `COUNT(DISTINCT sk_id_curr)` | Application (`sk_id_curr`) | `fct_loan_applications` | Product / Growth | Must equal `307,511` in training mart; watch for fan-out if joined to child tables |
| **Approval Rate (%)** | Share of applications approved (Auto-Approve + Approved Manual Reviews) under a policy cutoff | `Approved Applications / Total Applications` | Portfolio / Segment | `mart_scored_applications` | Product / CRO | Simulated using calibrated PD threshold + Power BI What-If parameter |
| **Observed Default Rate (%)** | Share of disbursed loans experiencing payment difficulties (`target = 1`) | `SUM(target) / COUNT(DISTINCT sk_id_curr)` | Portfolio / Segment | `fct_loan_applications` | CRO | Overall baseline is **~8.07%**; small segments require 95% Wilson CI |
| **Exposure at Default (EAD)** | Total credit principal exposed to potential loss | `SUM(amt_credit)` | Application / Portfolio | `fct_loan_applications` | CRO / Finance | Original dataset currency units (not INR) |
| **Expected Credit Loss (ECL)** | Probability-weighted expected principal loss on approved loans | `SUM(calibrated_pd * lgd_pct * amt_credit)` | Application / Portfolio | `mart_scored_applications` | CRO / Finance | Requires **calibrated** PD; `lgd_pct` defaults to `0.60` (illustrative assumption) |
| **Expected Loss Rate (%)** | Expected credit loss per unit of disbursed principal | `SUM(ecl) / SUM(approved_amt_credit)` | Portfolio / Tier | `mart_scored_applications` | CRO | Scale-invariant across currencies; best headline risk KPI |
| **Net Risk-Adjusted Contribution (NRAC)** | Expected net profit after expected credit losses and manual review costs | `SUM((1 - calibrated_pd) * yield_pct * amt_credit) - SUM(ecl) - (manual_reviews * unit_review_cost)` | Portfolio / Policy | `mart_scored_applications` | CRO / Product | Policy simulation metric; `yield_pct` (16%) & review cost are configurable assumptions |

---

## 2. Applicant Affordability & Behavioral Risk Metrics (Engineered Features)

| Metric Name | Business Definition | Exact Formula | Grain | Source Table(s) | Owner | Known Caveat / Quirk |
|---|---|---|---|---|---|---|
| **Annuity-to-Income Ratio** | Share of applicant's annual income consumed by loan annuity payments | `amt_annuity / NULLIF(amt_income_total, 0)` | Application (`sk_id_curr`) | `fct_loan_applications` | Credit Risk | Guard against `NULL` `amt_annuity` (12 rows) and extreme income outliers |
| **Credit-to-Income Ratio** | Total loan leverage relative to stated annual income | `amt_credit / NULLIF(amt_income_total, 0)` | Application (`sk_id_curr`) | `fct_loan_applications` | Credit Risk | High values (>6x) signal over-leveraging or misreported income |
| **Employment Tenure (Years)** | Verified years employed prior to application | `CASE WHEN days_employed = 365243 THEN NULL ELSE ABS(days_employed) / 365.25 END` | Application (`sk_id_curr`) | `dim_applicant_profile` | Credit Risk | **`365243` (~18% of rows)** is a sentinel placeholder (mostly pensioners/unemployed); pair with `is_days_employed_anomaly` flag |
| **Bureau Active Debt Utilization** | Ratio of active external credit bureau debt to total active credit limits | `SUM(amt_credit_sum_debt) / NULLIF(SUM(amt_credit_sum), 0)` *(where `credit_active = 'Active'`)* | Applicant (`sk_id_curr`) | `int_bureau_agg` | Credit Risk | Missing (~14% of applicants) = **thin-file / no bureau record** (preserve as explicit signal, do not drop) |
| **Installment Late Payment Rate (%)** | Share of historical installments paid past scheduled due date | `COUNT(CASE WHEN days_entry_payment > days_instalment THEN 1 END) / COUNT(*)` | Applicant (`sk_id_curr`) | `int_installments_agg` | Credit Risk | `days_entry_payment` & `days_instalment` are negative offsets; `entry > instalment` means **paid late** |
| **Average Days Past Due (DPD)** | Mean lateness (in days) across historical paid installments (floored at 0) | `AVG(GREATEST(days_entry_payment - days_instalment, 0))` | Applicant (`sk_id_curr`) | `int_installments_agg` | Credit Risk | Must filter out `NULL` `days_entry_payment` before computing |
| **Prior Application Refusal Rate (%)** | Share of applicant's past Home Credit applications that were refused | `COUNT(CASE WHEN name_contract_status = 'Refused' THEN 1 END) / COUNT(*)` | Applicant (`sk_id_curr`) | `int_prev_app_agg` | Credit Ops | Strong behavioral predictor of repeat high-risk credit-seeking |

---

## 3. Model & Data Governance Metrics

| Metric Name | Business Definition | Exact Formula | Grain | Source Table(s) | Owner | Known Caveat / Quirk |
|---|---|---|---|---|---|---|
| **KS-Statistic (Kolmogorov-Smirnov)** | Maximum separation between cumulative default and non-default score distributions | `MAX(|CDF_default(s) - CDF_non_default(s)|)` | Model Holdout | `src/ml/evaluate_ecl.py` | Risk Analytics | BFSI standard: `0.35–0.50` is strong for retail unsecured lending |
| **PR-AUC (Average Precision)** | Area under Precision-Recall curve | Precision-Recall integral | Model Holdout | `src/ml/evaluate_ecl.py` | Risk Analytics | Preferred over ROC-AUC under 8.1% class imbalance (baseline = `0.081`) |
| **Brier Score** | Mean squared error of predicted default probabilities vs. actual outcomes | `AVG((calibrated_pd - target)^2)` | Model Holdout | `src/ml/evaluate_ecl.py` | Risk Analytics | Lower is better; proves PD calibration quality for ECL math |
| **Population Stability Index (PSI)** | Measures score/feature distribution shift between train and unseen test data | `SUM((Actual% - Expected%) * LN(Actual% / Expected%))` | Model / Feature | `src/ml/drift_psi.py` | Risk Governance | `< 0.10` stable; `0.10–0.25` monitor; `> 0.25` retrain |
