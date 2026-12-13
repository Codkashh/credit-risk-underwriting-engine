# Phase 6: Advanced SQL Analytics Findings

All 6 queries executed live on the 58.5M-row DuckDB warehouse (`marts` + `staging` layers).

## Q1: Prior Application Refusal Funnel vs. Current Default Rate
*Runtime: `2.11s`*

| refusal_bucket | applications | pct_of_portfolio | defaults | default_rate_pct | pct_of_all_defaults | avg_loan_size |
| --- | --- | --- | --- | --- | --- | --- |
| 1. No Prior Applications (New) | 16,454 | 5.35 | 980.0 | 5.96 | 3.95 | 742696.0 |
| 2. 0% Prior Refusals (Clean) | 190,763 | 62.03 | 13493.0 | 7.07 | 54.35 | 605617.0 |
| 3. 1% - 25% Refused | 47,397 | 15.41 | 3846.0 | 8.11 | 15.49 | 573737.0 |
| 4. 26% - 50% Refused | 41,739 | 13.57 | 4729.0 | 11.33 | 19.05 | 555132.0 |
| 5. >50% Prior Refusals (High Risk) | 11,158 | 3.63 | 1777.0 | 15.93 | 7.16 | 546108.0 |

**So What:** Applicants with >50% prior refusals default at a dramatically higher rate than clean repeat applicants. **Action:** Trigger mandatory manual underwriting or stricter PD cutoffs whenever `prev_app_refusal_rate > 0.25`.

## Q2: Installment Repayment Vintage Curve (Months 1-12) with Cumulative Running Avg
*Runtime: `0.01s`*

| loan_tenure_month | non_defaulter_late_pct | defaulter_late_pct | risk_spread_pct_pts | defaulter_cum_avg_late_pct |
| --- | --- | --- | --- | --- |
| 1.0 | 4.14 | 5.63 | 1.49 | 5.63 |
| 2.0 | 5.27 | 6.91 | 1.64 | 6.27 |
| 3.0 | 6.6 | 8.85 | 2.25 | 7.13 |
| 4.0 | 7.61 | 10.01 | 2.4 | 7.85 |
| 5.0 | 8.93 | 11.93 | 3.0 | 8.67 |
| 6.0 | 10.01 | 12.71 | 2.7 | 9.34 |
| 7.0 | 10.23 | 13.01 | 2.78 | 9.87 |
| 8.0 | 11.23 | 13.97 | 2.74 | 10.38 |
| 9.0 | 12.14 | 15.05 | 2.91 | 10.9 |
| 10.0 | 12.87 | 15.69 | 2.82 | 11.38 |
| 11.0 | 12.8 | 16.13 | 3.33 | 11.81 |
| 12.0 | 12.88 | 15.76 | 2.88 | 12.14 |

**So What:** Future defaulters already show a persistent late-payment spread starting from Month 1 of prior loans. **Action:** Early installment delinquency (Months 1–3) is an immediate early-warning signal for cross-sell/top-up loan blocks.

## Q3: Behavioral Credit RFM Risk Segmentation (NTILE Window Functions)
*Runtime: `0.11s`*

| behavioral_segment | applications | default_rate_pct | total_exposure_millions | risk_rank |
| --- | --- | --- | --- | --- |
| Critical: High-Exposure Recent Delinquent | 7,358 | 12.88 | 6128.88 | 1 |
| Watchlist: Recent Slippage (<6m) | 27,960 | 12.0 | 15436.44 | 2 |
| High Risk: Frequent Late Payer | 32,399 | 11.77 | 15923.38 | 3 |
| Moderate: Occasional Past Delays | 87,282 | 7.41 | 53950.04 | 4 |
| Prime: Zero Historical Late Payments | 136,644 | 6.8 | 80823.01 | 5 |
| New-to-Installments (No History) | 15,868 | 5.98 | 11945.33 | 6 |

**So What:** Behavioral RFM segmentation isolates high-exposure recent delinquents vs. zero-delay prime payers without relying solely on external bureau scores. **Action:** Auto-fast-track Prime repeat payers and tighten limits on Recent Slippage.

## Q4: Rolling 3-Month & 6-Month Bureau Delinquency Trend (Months -12 to -1 before application)
*Runtime: `0.67s`*

| months_balance | non_def_dpd_pct | def_dpd_pct | def_rolling_3m_pct | def_rolling_6m_pct |
| --- | --- | --- | --- | --- |
| -12.0 | 1.15 | 1.76 | 1.76 | 1.76 |
| -11.0 | 1.16 | 1.9 | 1.83 | 1.83 |
| -10.0 | 1.18 | 1.85 | 1.83 | 1.83 |
| -9.0 | 1.19 | 1.74 | 1.83 | 1.81 |
| -8.0 | 1.2 | 1.97 | 1.85 | 1.84 |
| -7.0 | 1.21 | 1.86 | 1.86 | 1.85 |
| -6.0 | 1.17 | 1.92 | 1.92 | 1.87 |
| -5.0 | 1.17 | 1.93 | 1.9 | 1.88 |
| -4.0 | 1.23 | 1.97 | 1.94 | 1.9 |
| -3.0 | 1.23 | 2.08 | 1.99 | 1.96 |
| -2.0 | 1.24 | 2.22 | 2.09 | 2.0 |
| -1.0 | 1.3 | 2.4 | 2.23 | 2.09 |

**So What:** Rolling 3m/6m bureau DPD rates climb steeply in the final 6 months before application for defaulters. **Action:** Prioritize recent-window (6–12m) delinquency velocity over lifetime averages in ML feature engineering.

## Q5: Thin-File vs. Thick-File x External Score Quartile Matrix
*Runtime: `0.18s`*

| credit_file_depth | ext_score_quartile | applications | default_rate_pct | avg_credit |
| --- | --- | --- | --- | --- |
| Light-File (1-2 Credits) | No External Score | 43 | 13.95 | 412110.0 |
| Light-File (1-2 Credits) | Q1 | 17,757 | 17.47 | 488433.0 |
| Light-File (1-2 Credits) | Q2 | 17,289 | 8.29 | 547433.0 |
| Light-File (1-2 Credits) | Q3 | 17,317 | 4.72 | 596400.0 |
| Light-File (1-2 Credits) | Q4 | 19,301 | 2.71 | 650324.0 |
| Thick-File (3+ Credits) | No External Score | 41 | 0.0 | 579629.0 |
| Thick-File (3+ Credits) | Q1 | 45,041 | 17.1 | 542847.0 |
| Thick-File (3+ Credits) | Q2 | 51,202 | 7.22 | 604371.0 |
| Thick-File (3+ Credits) | Q3 | 50,757 | 4.09 | 646379.0 |
| Thick-File (3+ Credits) | Q4 | 44,743 | 2.25 | 682097.0 |
| Thin-File (No Bureau) | No External Score | 88 | 9.09 | 457343.0 |
| Thin-File (No Bureau) | Q1 | 14,037 | 17.63 | 478212.0 |
| Thin-File (No Bureau) | Q2 | 8,344 | 9.5 | 531850.0 |
| Thin-File (No Bureau) | Q3 | 8,761 | 7.16 | 576722.0 |
| Thin-File (No Bureau) | Q4 | 12,790 | 4.33 | 639728.0 |

**So What:** External score quartiles (`Q1` lowest to `Q4` highest) separate risk massively across *both* thin-file and thick-file borrowers. **Action:** Combine `credit_file_depth` with `ext_source_mean` for risk-based pricing tiers.

## Q6: SCD Type 2 Contract Status Transition Risk (Active -> Demand vs. Active -> Completed)
*Runtime: `0.51s`*

| scd2_lifecycle_group | applications | default_rate_pct |
| --- | --- | --- |
| Ever Transitioned to Demand (Collection) | 312 | 16.99 |
| Active / Other POS History Only | 32,508 | 9.63 |
| Completed Prior POS Loan Cleanly | 256,624 | 7.96 |
| No POS/Cash History | 18,067 | 6.66 |

**So What:** SCD Type 2 lifecycle transitions (`Active -> Demand`) flag severe historical collection stress compared to clean `Active -> Completed` closures. **Action:** Include SCD2 `ever_hit_demand` as a hard-rule underwriting warning flag.
