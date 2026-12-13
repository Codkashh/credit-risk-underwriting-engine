-- Phase 6: Advanced SQL Analytics Suite (CTEs, Window Functions, Cohorts, RFM Risk, Rolling Metrics, SCD2)

-- [Q1] Prior Application Refusal Funnel vs. Current Default Rate
WITH refusal_buckets AS (
    SELECT
        sk_id_curr,
        target,
        amt_credit,
        CASE
            WHEN prev_app_total = 0 THEN '1. No Prior Applications (New)'
            WHEN prev_app_refusal_rate = 0 THEN '2. 0% Prior Refusals (Clean)'
            WHEN prev_app_refusal_rate <= 0.25 THEN '3. 1% - 25% Refused'
            WHEN prev_app_refusal_rate <= 0.50 THEN '4. 26% - 50% Refused'
            ELSE '5. >50% Prior Refusals (High Risk)'
        END AS refusal_bucket
    FROM marts.fct_loan_applications
)
SELECT
    refusal_bucket,
    COUNT(*) AS applications,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_portfolio,
    SUM(target) AS defaults,
    ROUND(100.0 * AVG(target), 2) AS default_rate_pct,
    ROUND(100.0 * SUM(target) / SUM(SUM(target)) OVER (), 2) AS pct_of_all_defaults,
    ROUND(AVG(amt_credit), 0) AS avg_loan_size
FROM refusal_buckets
GROUP BY refusal_bucket
ORDER BY refusal_bucket;

-- [Q2] Installment Repayment Vintage Curve (Months 1-12) with Cumulative Running Avg
SELECT
    loan_tenure_month,
    MAX(CASE WHEN current_loan_default_flag = 0 THEN ROUND(100.0 * late_payment_rate, 2) END) AS non_defaulter_late_pct,
    MAX(CASE WHEN current_loan_default_flag = 1 THEN ROUND(100.0 * late_payment_rate, 2) END) AS defaulter_late_pct,
    ROUND(
        MAX(CASE WHEN current_loan_default_flag = 1 THEN 100.0 * late_payment_rate END)
        - MAX(CASE WHEN current_loan_default_flag = 0 THEN 100.0 * late_payment_rate END),
        2
    ) AS risk_spread_pct_pts,
    ROUND(
        AVG(MAX(CASE WHEN current_loan_default_flag = 1 THEN 100.0 * late_payment_rate END)) OVER (
            ORDER BY loan_tenure_month
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ),
        2
    ) AS defaulter_cum_avg_late_pct
FROM marts.fct_installment_vintage_monthly
WHERE loan_tenure_month <= 12
GROUP BY loan_tenure_month
ORDER BY loan_tenure_month;

-- [Q3] Behavioral Credit RFM Risk Segmentation (NTILE Window Functions)
WITH scored_rfm AS (
    SELECT
        sk_id_curr,
        target,
        amt_credit,
        inst_total_count,
        inst_late_payment_rate,
        inst_last_late_payment_days,
        CASE WHEN inst_total_count > 0 THEN NTILE(4) OVER (ORDER BY COALESCE(inst_late_payment_rate, 0)) END AS freq_quartile,
        NTILE(4) OVER (ORDER BY amt_credit) AS monetary_quartile
    FROM marts.fct_loan_applications
),
segments AS (
    SELECT
        sk_id_curr,
        target,
        amt_credit,
        CASE
            WHEN inst_total_count = 0 THEN 'New-to-Installments (No History)'
            WHEN inst_late_payment_rate >= 0.20 AND inst_last_late_payment_days >= -365 AND monetary_quartile >= 3
                THEN 'Critical: High-Exposure Recent Delinquent'
            WHEN inst_late_payment_rate >= 0.20 THEN 'High Risk: Frequent Late Payer'
            WHEN inst_late_payment_rate > 0 AND inst_last_late_payment_days >= -180 THEN 'Watchlist: Recent Slippage (<6m)'
            WHEN inst_late_payment_rate = 0 THEN 'Prime: Zero Historical Late Payments'
            ELSE 'Moderate: Occasional Past Delays'
        END AS behavioral_segment
    FROM scored_rfm
)
SELECT
    behavioral_segment,
    COUNT(*) AS applications,
    ROUND(100.0 * AVG(target), 2) AS default_rate_pct,
    ROUND(SUM(amt_credit) / 1e6, 2) AS total_exposure_millions,
    DENSE_RANK() OVER (ORDER BY AVG(target) DESC) AS risk_rank
FROM segments
GROUP BY behavioral_segment
ORDER BY risk_rank;

-- [Q4] Rolling 3-Month & 6-Month Bureau Delinquency Trend (Months -12 to -1 before application)
WITH monthly_bureau_dpd AS (
    SELECT
        bb.months_balance,
        a.target,
        AVG(CASE WHEN bb.is_dpd_month THEN 100.0 ELSE 0.0 END) AS dpd_rate_pct
    FROM staging.stg_bureau_balance bb
    INNER JOIN staging.stg_application_train a ON bb.sk_id_curr = a.sk_id_curr
    WHERE bb.months_balance BETWEEN -18 AND -1
    GROUP BY bb.months_balance, a.target
),
pivoted AS (
    SELECT
        months_balance,
        MAX(CASE WHEN target = 0 THEN dpd_rate_pct END) AS non_def_dpd_pct,
        MAX(CASE WHEN target = 1 THEN dpd_rate_pct END) AS def_dpd_pct
    FROM monthly_bureau_dpd
    GROUP BY months_balance
)
SELECT
    months_balance,
    ROUND(non_def_dpd_pct, 2) AS non_def_dpd_pct,
    ROUND(def_dpd_pct, 2) AS def_dpd_pct,
    ROUND(AVG(def_dpd_pct) OVER (ORDER BY months_balance ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS def_rolling_3m_pct,
    ROUND(AVG(def_dpd_pct) OVER (ORDER BY months_balance ROWS BETWEEN 5 PRECEDING AND CURRENT ROW), 2) AS def_rolling_6m_pct
FROM pivoted
WHERE months_balance >= -12
ORDER BY months_balance;

-- [Q5] Thin-File vs. Thick-File x External Score Quartile Matrix
WITH base AS (
    SELECT
        f.sk_id_curr,
        f.target,
        f.amt_credit,
        d.credit_file_depth,
        CASE
            WHEN f.ext_source_mean IS NULL THEN 'No External Score'
            ELSE 'Q' || CAST(NTILE(4) OVER (PARTITION BY (f.ext_source_mean IS NOT NULL) ORDER BY f.ext_source_mean) AS VARCHAR)
        END AS ext_score_quartile
    FROM marts.fct_loan_applications f
    INNER JOIN marts.dim_applicant_profile d ON f.sk_id_curr = d.sk_id_curr
)
SELECT
    credit_file_depth,
    ext_score_quartile,
    COUNT(*) AS applications,
    ROUND(100.0 * AVG(target), 2) AS default_rate_pct,
    ROUND(AVG(amt_credit), 0) AS avg_credit
FROM base
GROUP BY credit_file_depth, ext_score_quartile
ORDER BY credit_file_depth, ext_score_quartile;

-- [Q6] SCD Type 2 Contract Status Transition Risk (Active -> Demand vs. Active -> Completed)
WITH transitions AS (
    SELECT
        sk_id_curr,
        sk_id_prev,
        LAG(contract_status) OVER (PARTITION BY sk_id_prev ORDER BY valid_from_month) AS prev_status,
        contract_status AS curr_status
    FROM marts.dim_credit_account_status_scd2
),
applicant_flags AS (
    SELECT
        sk_id_curr,
        MAX(CASE WHEN curr_status = 'Demand' THEN 1 ELSE 0 END) AS ever_hit_demand,
        MAX(CASE WHEN prev_status = 'Active' AND curr_status = 'Completed' THEN 1 ELSE 0 END) AS ever_completed_cleanly
    FROM transitions
    GROUP BY sk_id_curr
)
SELECT
    CASE
        WHEN af.sk_id_curr IS NULL THEN 'No POS/Cash History'
        WHEN af.ever_hit_demand = 1 THEN 'Ever Transitioned to Demand (Collection)'
        WHEN af.ever_completed_cleanly = 1 THEN 'Completed Prior POS Loan Cleanly'
        ELSE 'Active / Other POS History Only'
    END AS scd2_lifecycle_group,
    COUNT(*) AS applications,
    ROUND(100.0 * AVG(f.target), 2) AS default_rate_pct
FROM marts.fct_loan_applications f
LEFT JOIN applicant_flags af ON f.sk_id_curr = af.sk_id_curr
GROUP BY 1
ORDER BY default_rate_pct DESC;
