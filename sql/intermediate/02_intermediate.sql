-- Phase 5: Layer 2 - Intermediate (Grain-safe aggregations to sk_id_curr to prevent fan-out)
CREATE SCHEMA IF NOT EXISTS intermediate;

-- 1. Intermediate: Bureau + Bureau Balance aggregated to sk_id_curr
CREATE OR REPLACE TABLE intermediate.int_bureau_agg AS
WITH bb_by_curr AS (
    SELECT
        sk_id_curr,
        COUNT(*) AS bureau_bal_months_total,
        SUM(CASE WHEN is_dpd_month THEN 1 ELSE 0 END) AS bureau_bal_dpd_months,
        SUM(CASE WHEN is_severe_dpd_month THEN 1 ELSE 0 END) AS bureau_bal_severe_dpd_months,
        AVG(CASE WHEN is_dpd_month THEN 1.0 ELSE 0.0 END) AS bureau_bal_dpd_rate
    FROM staging.stg_bureau_balance
    GROUP BY sk_id_curr
),
bureau_by_curr AS (
    SELECT
        sk_id_curr,
        COUNT(*) AS bureau_total_credits,
        SUM(CASE WHEN is_active_credit THEN 1 ELSE 0 END) AS bureau_active_credits,
        SUM(CASE WHEN is_overdue THEN 1 ELSE 0 END) AS bureau_overdue_credits,
        SUM(CASE WHEN is_active_credit THEN COALESCE(amt_credit_sum, 0) ELSE 0 END) AS bureau_active_credit_sum,
        SUM(CASE WHEN is_active_credit THEN COALESCE(amt_credit_sum_debt, 0) ELSE 0 END) AS bureau_active_debt_sum,
        SUM(COALESCE(amt_credit_sum_overdue, 0)) AS bureau_total_overdue_amt,
        MAX(credit_day_overdue) AS bureau_max_day_overdue,
        MIN(days_credit) AS bureau_oldest_credit_days,
        MAX(days_credit) AS bureau_most_recent_credit_days
    FROM staging.stg_bureau
    GROUP BY sk_id_curr
)
SELECT
    b.sk_id_curr,
    TRUE AS has_bureau_history,
    b.bureau_total_credits,
    b.bureau_active_credits,
    b.bureau_overdue_credits,
    b.bureau_active_credit_sum,
    b.bureau_active_debt_sum,
    b.bureau_active_debt_sum / NULLIF(b.bureau_active_credit_sum, 0) AS bureau_active_debt_utilization,
    b.bureau_total_overdue_amt,
    b.bureau_max_day_overdue,
    b.bureau_oldest_credit_days,
    b.bureau_most_recent_credit_days,
    COALESCE(bb.bureau_bal_months_total, 0) AS bureau_bal_months_total,
    COALESCE(bb.bureau_bal_dpd_months, 0) AS bureau_bal_dpd_months,
    COALESCE(bb.bureau_bal_severe_dpd_months, 0) AS bureau_bal_severe_dpd_months,
    bb.bureau_bal_dpd_rate
FROM bureau_by_curr b
LEFT JOIN bb_by_curr bb ON b.sk_id_curr = bb.sk_id_curr;

-- 2. Intermediate: Previous Applications aggregated to sk_id_curr
CREATE OR REPLACE TABLE intermediate.int_prev_app_agg AS
SELECT
    sk_id_curr,
    COUNT(*) AS prev_app_total,
    SUM(CASE WHEN is_approved THEN 1 ELSE 0 END) AS prev_app_approved_cnt,
    SUM(CASE WHEN is_refused THEN 1 ELSE 0 END) AS prev_app_refused_cnt,
    AVG(CASE WHEN is_refused THEN 1.0 ELSE 0.0 END) AS prev_app_refusal_rate,
    AVG(amt_credit / NULLIF(amt_application, 0)) AS prev_app_credit_to_applied_ratio,
    MAX(days_decision) AS prev_app_last_decision_days
FROM staging.stg_previous_application
GROUP BY sk_id_curr;

-- 3. Intermediate: Installments Payments aggregated to sk_id_curr (13.6M rows -> ~339K rows)
CREATE OR REPLACE TABLE intermediate.int_installments_agg AS
SELECT
    sk_id_curr,
    COUNT(*) AS inst_total_count,
    AVG(CASE WHEN is_late_payment THEN 1.0 ELSE 0.0 END) AS inst_late_payment_rate,
    AVG(CASE WHEN days_instalment >= -365 AND is_late_payment IS NOT NULL THEN CASE WHEN is_late_payment THEN 1.0 ELSE 0.0 END END) AS inst_late_rate_last_12m,
    AVG(days_past_due) AS inst_avg_dpd,
    MAX(days_past_due) AS inst_max_dpd,
    AVG(CASE WHEN is_underpaid THEN 1.0 ELSE 0.0 END) AS inst_underpayment_rate,
    SUM(COALESCE(amt_payment, 0)) / NULLIF(SUM(COALESCE(amt_instalment, 0)), 0) AS inst_paid_to_billed_ratio,
    MAX(CASE WHEN is_late_payment THEN days_entry_payment END) AS inst_last_late_payment_days
FROM staging.stg_installments_payments
GROUP BY sk_id_curr;

-- 4. Intermediate: POS CASH Balance aggregated to sk_id_curr (10.0M rows -> ~337K rows)
CREATE OR REPLACE TABLE intermediate.int_pos_cash_agg AS
SELECT
    sk_id_curr,
    COUNT(DISTINCT sk_id_prev) AS pos_distinct_contracts,
    COUNT(*) AS pos_total_months,
    MAX(sk_dpd) AS pos_max_dpd,
    MAX(sk_dpd_def) AS pos_max_dpd_def,
    AVG(CASE WHEN sk_dpd > 0 THEN 1.0 ELSE 0.0 END) AS pos_dpd_month_rate
FROM staging.stg_pos_cash_balance
GROUP BY sk_id_curr;

-- 5. Intermediate: Credit Card Balance aggregated to sk_id_curr (3.84M rows -> ~103K rows)
CREATE OR REPLACE TABLE intermediate.int_credit_card_agg AS
SELECT
    sk_id_curr,
    COUNT(DISTINCT sk_id_prev) AS cc_distinct_cards,
    COUNT(*) AS cc_total_months,
    AVG(cc_utilization_ratio) AS cc_avg_utilization,
    MAX(cc_utilization_ratio) AS cc_max_utilization,
    MAX(sk_dpd) AS cc_max_dpd,
    AVG(CASE WHEN sk_dpd > 0 THEN 1.0 ELSE 0.0 END) AS cc_dpd_month_rate,
    SUM(COALESCE(amt_drawings_atm_current, 0)) AS cc_total_atm_drawings
FROM staging.stg_credit_card_balance
GROUP BY sk_id_curr;
