-- Phase 5: Layer 3 - Star Schema Marts + Authentic SCD Type 2 Dimension
CREATE SCHEMA IF NOT EXISTS marts;

-- 1. Dimension: Contract Type
CREATE OR REPLACE TABLE marts.dim_contract_type AS
SELECT
    ROW_NUMBER() OVER (ORDER BY contract_type) AS contract_type_key,
    contract_type
FROM (
    SELECT DISTINCT contract_type FROM staging.stg_application_train
);

-- 2. Dimension: Applicant Profile (Grain: 1 row per sk_id_curr in train)
CREATE OR REPLACE TABLE marts.dim_applicant_profile AS
SELECT
    a.sk_id_curr,
    a.gender,
    a.age_years,
    CASE
        WHEN a.age_years < 25 THEN '18-24'
        WHEN a.age_years < 35 THEN '25-34'
        WHEN a.age_years < 45 THEN '35-44'
        WHEN a.age_years < 55 THEN '45-54'
        ELSE '55+'
    END AS age_band,
    a.employment_years,
    a.is_days_employed_anomaly,
    a.income_type,
    a.education_type,
    a.family_status,
    a.housing_type,
    a.organization_type,
    a.occupation_type,
    a.owns_car,
    a.owns_realty,
    a.cnt_children,
    a.region_rating_client,
    a.region_rating_client_w_city,
    COALESCE(b.has_bureau_history, FALSE) AS has_bureau_history,
    CASE
        WHEN COALESCE(b.has_bureau_history, FALSE) = FALSE THEN 'Thin-File (No Bureau)'
        WHEN b.bureau_total_credits <= 2 THEN 'Light-File (1-2 Credits)'
        ELSE 'Thick-File (3+ Credits)'
    END AS credit_file_depth
FROM staging.stg_application_train a
LEFT JOIN intermediate.int_bureau_agg b ON a.sk_id_curr = b.sk_id_curr;

-- 3. Authentic SCD Type 2 Dimension: POS/Cash Contract Status History
-- Tracks exact monthly state transitions (e.g. Active -> Signed -> Completed -> Demand)
-- using island-and-gaps windowing over 10M rows of POS_CASH_balance.
CREATE OR REPLACE TABLE marts.dim_credit_account_status_scd2 AS
WITH ordered_status AS (
    SELECT
        sk_id_prev,
        sk_id_curr,
        months_balance,
        contract_status,
        LAG(contract_status) OVER (
            PARTITION BY sk_id_prev
            ORDER BY months_balance ASC
        ) AS prev_status
    FROM staging.stg_pos_cash_balance
),
islands AS (
    SELECT
        sk_id_prev,
        sk_id_curr,
        months_balance,
        contract_status,
        SUM(CASE WHEN prev_status IS NULL OR contract_status <> prev_status THEN 1 ELSE 0 END) OVER (
            PARTITION BY sk_id_prev
            ORDER BY months_balance ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS status_group_id
    FROM ordered_status
),
grouped_periods AS (
    SELECT
        sk_id_prev,
        ANY_VALUE(sk_id_curr) AS sk_id_curr,
        contract_status,
        status_group_id,
        MIN(months_balance) AS valid_from_month,
        MAX(months_balance) AS valid_to_month,
        COUNT(*) AS observed_months
    FROM islands
    GROUP BY sk_id_prev, contract_status, status_group_id
)
SELECT
    ROW_NUMBER() OVER (ORDER BY sk_id_prev, valid_from_month) AS scd2_key,
    sk_id_prev,
    sk_id_curr,
    contract_status,
    valid_from_month,
    valid_to_month,
    observed_months,
    (status_group_id = MAX(status_group_id) OVER (PARTITION BY sk_id_prev)) AS is_current
FROM grouped_periods;

-- 4. Fact Table: Loan Applications (Exact grain: 307,511 rows, zero fan-out)
CREATE OR REPLACE TABLE marts.fct_loan_applications AS
SELECT
    a.sk_id_curr,
    ct.contract_type_key,
    a.target,
    a.amt_income_total,
    a.amt_credit,
    a.amt_annuity,
    a.amt_goods_price,
    a.age_years,
    a.employment_years,
    a.is_days_employed_anomaly,
    a.registration_years,
    a.id_publish_years,
    a.annuity_to_income_ratio,
    a.credit_to_income_ratio,
    a.credit_to_goods_ratio,
    a.annuity_to_credit_ratio,
    a.ext_source_1,
    a.ext_source_2,
    a.ext_source_3,
    a.ext_source_missing_cnt,
    a.ext_source_mean,
    a.obs_30_cnt_social_circle,
    a.def_30_cnt_social_circle,
    a.amt_req_credit_bureau_year,
    -- Bureau features
    COALESCE(b.has_bureau_history, FALSE) AS has_bureau_history,
    COALESCE(b.bureau_total_credits, 0) AS bureau_total_credits,
    COALESCE(b.bureau_active_credits, 0) AS bureau_active_credits,
    COALESCE(b.bureau_overdue_credits, 0) AS bureau_overdue_credits,
    COALESCE(b.bureau_active_credit_sum, 0.0) AS bureau_active_credit_sum,
    COALESCE(b.bureau_active_debt_sum, 0.0) AS bureau_active_debt_sum,
    b.bureau_active_debt_utilization,
    COALESCE(b.bureau_total_overdue_amt, 0.0) AS bureau_total_overdue_amt,
    b.bureau_max_day_overdue,
    b.bureau_oldest_credit_days,
    b.bureau_most_recent_credit_days,
    COALESCE(b.bureau_bal_months_total, 0) AS bureau_bal_months_total,
    COALESCE(b.bureau_bal_dpd_months, 0) AS bureau_bal_dpd_months,
    COALESCE(b.bureau_bal_severe_dpd_months, 0) AS bureau_bal_severe_dpd_months,
    b.bureau_bal_dpd_rate,
    -- Previous application features
    COALESCE(p.prev_app_total, 0) AS prev_app_total,
    COALESCE(p.prev_app_approved_cnt, 0) AS prev_app_approved_cnt,
    COALESCE(p.prev_app_refused_cnt, 0) AS prev_app_refused_cnt,
    p.prev_app_refusal_rate,
    p.prev_app_credit_to_applied_ratio,
    p.prev_app_last_decision_days,
    -- Installments repayment features
    COALESCE(i.inst_total_count, 0) AS inst_total_count,
    i.inst_late_payment_rate,
    i.inst_late_rate_last_12m,
    i.inst_avg_dpd,
    i.inst_max_dpd,
    i.inst_underpayment_rate,
    i.inst_paid_to_billed_ratio,
    i.inst_last_late_payment_days,
    -- POS CASH features
    COALESCE(pos.pos_distinct_contracts, 0) AS pos_distinct_contracts,
    COALESCE(pos.pos_total_months, 0) AS pos_total_months,
    pos.pos_max_dpd,
    pos.pos_max_dpd_def,
    pos.pos_dpd_month_rate,
    -- Credit Card features
    COALESCE(cc.cc_distinct_cards, 0) AS cc_distinct_cards,
    COALESCE(cc.cc_total_months, 0) AS cc_total_months,
    cc.cc_avg_utilization,
    cc.cc_max_utilization,
    cc.cc_max_dpd,
    cc.cc_dpd_month_rate,
    COALESCE(cc.cc_total_atm_drawings, 0.0) AS cc_total_atm_drawings
FROM staging.stg_application_train a
LEFT JOIN marts.dim_contract_type ct ON a.contract_type = ct.contract_type
LEFT JOIN intermediate.int_bureau_agg b ON a.sk_id_curr = b.sk_id_curr
LEFT JOIN intermediate.int_prev_app_agg p ON a.sk_id_curr = p.sk_id_curr
LEFT JOIN intermediate.int_installments_agg i ON a.sk_id_curr = i.sk_id_curr
LEFT JOIN intermediate.int_pos_cash_agg pos ON a.sk_id_curr = pos.sk_id_curr
LEFT JOIN intermediate.int_credit_card_agg cc ON a.sk_id_curr = cc.sk_id_curr;

-- 5. Fact Table (Test / Unseen Scoring Set): Exact grain 48,744 rows (for PSI drift & inference)
CREATE OR REPLACE TABLE marts.fct_loan_applications_test AS
SELECT
    a.sk_id_curr,
    ct.contract_type_key,
    a.amt_income_total,
    a.amt_credit,
    a.amt_annuity,
    a.amt_goods_price,
    a.age_years,
    a.employment_years,
    a.is_days_employed_anomaly,
    a.registration_years,
    a.id_publish_years,
    a.annuity_to_income_ratio,
    a.credit_to_income_ratio,
    a.credit_to_goods_ratio,
    a.annuity_to_credit_ratio,
    a.ext_source_1,
    a.ext_source_2,
    a.ext_source_3,
    a.ext_source_missing_cnt,
    a.ext_source_mean,
    a.obs_30_cnt_social_circle,
    a.def_30_cnt_social_circle,
    a.amt_req_credit_bureau_year,
    COALESCE(b.has_bureau_history, FALSE) AS has_bureau_history,
    COALESCE(b.bureau_total_credits, 0) AS bureau_total_credits,
    COALESCE(b.bureau_active_credits, 0) AS bureau_active_credits,
    COALESCE(b.bureau_overdue_credits, 0) AS bureau_overdue_credits,
    COALESCE(b.bureau_active_credit_sum, 0.0) AS bureau_active_credit_sum,
    COALESCE(b.bureau_active_debt_sum, 0.0) AS bureau_active_debt_sum,
    b.bureau_active_debt_utilization,
    COALESCE(b.bureau_total_overdue_amt, 0.0) AS bureau_total_overdue_amt,
    b.bureau_max_day_overdue,
    b.bureau_oldest_credit_days,
    b.bureau_most_recent_credit_days,
    COALESCE(b.bureau_bal_months_total, 0) AS bureau_bal_months_total,
    COALESCE(b.bureau_bal_dpd_months, 0) AS bureau_bal_dpd_months,
    COALESCE(b.bureau_bal_severe_dpd_months, 0) AS bureau_bal_severe_dpd_months,
    b.bureau_bal_dpd_rate,
    COALESCE(p.prev_app_total, 0) AS prev_app_total,
    COALESCE(p.prev_app_approved_cnt, 0) AS prev_app_approved_cnt,
    COALESCE(p.prev_app_refused_cnt, 0) AS prev_app_refused_cnt,
    p.prev_app_refusal_rate,
    p.prev_app_credit_to_applied_ratio,
    p.prev_app_last_decision_days,
    COALESCE(i.inst_total_count, 0) AS inst_total_count,
    i.inst_late_payment_rate,
    i.inst_late_rate_last_12m,
    i.inst_avg_dpd,
    i.inst_max_dpd,
    i.inst_underpayment_rate,
    i.inst_paid_to_billed_ratio,
    i.inst_last_late_payment_days,
    COALESCE(pos.pos_distinct_contracts, 0) AS pos_distinct_contracts,
    COALESCE(pos.pos_total_months, 0) AS pos_total_months,
    pos.pos_max_dpd,
    pos.pos_max_dpd_def,
    pos.pos_dpd_month_rate,
    COALESCE(cc.cc_distinct_cards, 0) AS cc_distinct_cards,
    COALESCE(cc.cc_total_months, 0) AS cc_total_months,
    cc.cc_avg_utilization,
    cc.cc_max_utilization,
    cc.cc_max_dpd,
    cc.cc_dpd_month_rate,
    COALESCE(cc.cc_total_atm_drawings, 0.0) AS cc_total_atm_drawings
FROM staging.stg_application_test a
LEFT JOIN marts.dim_contract_type ct ON a.contract_type = ct.contract_type
LEFT JOIN intermediate.int_bureau_agg b ON a.sk_id_curr = b.sk_id_curr
LEFT JOIN intermediate.int_prev_app_agg p ON a.sk_id_curr = p.sk_id_curr
LEFT JOIN intermediate.int_installments_agg i ON a.sk_id_curr = i.sk_id_curr
LEFT JOIN intermediate.int_pos_cash_agg pos ON a.sk_id_curr = pos.sk_id_curr
LEFT JOIN intermediate.int_credit_card_agg cc ON a.sk_id_curr = cc.sk_id_curr;

-- 6. Aggregated Vintage Fact Table for Power BI (Installment tenure delinquency curves)
CREATE OR REPLACE TABLE marts.fct_installment_vintage_monthly AS
SELECT
    i.instalment_number AS loan_tenure_month,
    a.target AS current_loan_default_flag,
    COUNT(*) AS total_installments,
    SUM(CASE WHEN i.is_late_payment THEN 1 ELSE 0 END) AS late_installments,
    AVG(CASE WHEN i.is_late_payment THEN 1.0 ELSE 0.0 END) AS late_payment_rate,
    AVG(i.days_past_due) AS avg_dpd
FROM staging.stg_installments_payments i
INNER JOIN staging.stg_application_train a ON i.sk_id_curr = a.sk_id_curr
WHERE i.instalment_number BETWEEN 1 AND 36
  AND i.is_late_payment IS NOT NULL
GROUP BY i.instalment_number, a.target;
