-- Phase 5: Layer 1 - Staging (Clean naming, type safety, sentinel quarantine, orphan filtering)
CREATE SCHEMA IF NOT EXISTS staging;

-- 1. Staging: Application Train
CREATE OR REPLACE VIEW staging.stg_application_train AS
SELECT
    CAST(SK_ID_CURR AS BIGINT) AS sk_id_curr,
    CAST(TARGET AS INTEGER) AS target,
    NAME_CONTRACT_TYPE AS contract_type,
    CASE WHEN CODE_GENDER = 'XNA' THEN 'Unknown' ELSE CODE_GENDER END AS gender,
    FLAG_OWN_CAR = 'Y' AS owns_car,
    FLAG_OWN_REALTY = 'Y' AS owns_realty,
    CAST(CNT_CHILDREN AS INTEGER) AS cnt_children,
    CAST(AMT_INCOME_TOTAL AS DOUBLE) AS amt_income_total,
    CAST(AMT_CREDIT AS DOUBLE) AS amt_credit,
    CAST(AMT_ANNUITY AS DOUBLE) AS amt_annuity,
    CAST(AMT_GOODS_PRICE AS DOUBLE) AS amt_goods_price,
    NAME_INCOME_TYPE AS income_type,
    NAME_EDUCATION_TYPE AS education_type,
    NAME_FAMILY_STATUS AS family_status,
    NAME_HOUSING_TYPE AS housing_type,
    CASE WHEN ORGANIZATION_TYPE = 'XNA' THEN 'Not Applicable / Retired' ELSE ORGANIZATION_TYPE END AS organization_type,
    COALESCE(OCCUPATION_TYPE, 'Unknown') AS occupation_type,
    CAST(REGION_RATING_CLIENT AS INTEGER) AS region_rating_client,
    CAST(REGION_RATING_CLIENT_W_CITY AS INTEGER) AS region_rating_client_w_city,
    -- Time conversions (relative negative days -> positive years)
    ROUND(ABS(DAYS_BIRTH) / 365.25, 2) AS age_years,
    CASE
        WHEN DAYS_EMPLOYED = 365243 THEN NULL
        ELSE ROUND(ABS(DAYS_EMPLOYED) / 365.25, 2)
    END AS employment_years,
    (DAYS_EMPLOYED = 365243) AS is_days_employed_anomaly,
    ROUND(ABS(DAYS_REGISTRATION) / 365.25, 2) AS registration_years,
    ROUND(ABS(DAYS_ID_PUBLISH) / 365.25, 2) AS id_publish_years,
    -- Affordability ratios
    CAST(AMT_ANNUITY AS DOUBLE) / NULLIF(CAST(AMT_INCOME_TOTAL AS DOUBLE), 0) AS annuity_to_income_ratio,
    CAST(AMT_CREDIT AS DOUBLE) / NULLIF(CAST(AMT_INCOME_TOTAL AS DOUBLE), 0) AS credit_to_income_ratio,
    CAST(AMT_CREDIT AS DOUBLE) / NULLIF(CAST(AMT_GOODS_PRICE AS DOUBLE), 0) AS credit_to_goods_ratio,
    CAST(AMT_ANNUITY AS DOUBLE) / NULLIF(CAST(AMT_CREDIT AS DOUBLE), 0) AS annuity_to_credit_ratio,
    -- External bureau scores (preserve NULLs as thin-file signal)
    CAST(EXT_SOURCE_1 AS DOUBLE) AS ext_source_1,
    CAST(EXT_SOURCE_2 AS DOUBLE) AS ext_source_2,
    CAST(EXT_SOURCE_3 AS DOUBLE) AS ext_source_3,
    (CASE WHEN EXT_SOURCE_1 IS NULL THEN 1 ELSE 0 END
     + CASE WHEN EXT_SOURCE_2 IS NULL THEN 1 ELSE 0 END
     + CASE WHEN EXT_SOURCE_3 IS NULL THEN 1 ELSE 0 END) AS ext_source_missing_cnt,
    (COALESCE(EXT_SOURCE_1, 0) + COALESCE(EXT_SOURCE_2, 0) + COALESCE(EXT_SOURCE_3, 0))
        / NULLIF(
            (CASE WHEN EXT_SOURCE_1 IS NOT NULL THEN 1 ELSE 0 END
             + CASE WHEN EXT_SOURCE_2 IS NOT NULL THEN 1 ELSE 0 END
             + CASE WHEN EXT_SOURCE_3 IS NOT NULL THEN 1 ELSE 0 END),
            0
        ) AS ext_source_mean,
    CAST(OBS_30_CNT_SOCIAL_CIRCLE AS DOUBLE) AS obs_30_cnt_social_circle,
    CAST(DEF_30_CNT_SOCIAL_CIRCLE AS DOUBLE) AS def_30_cnt_social_circle,
    CAST(AMT_REQ_CREDIT_BUREAU_YEAR AS DOUBLE) AS amt_req_credit_bureau_year
FROM raw.application_train;

-- 2. Staging: Application Test (identical transformations, no target)
CREATE OR REPLACE VIEW staging.stg_application_test AS
SELECT
    CAST(SK_ID_CURR AS BIGINT) AS sk_id_curr,
    NAME_CONTRACT_TYPE AS contract_type,
    CASE WHEN CODE_GENDER = 'XNA' THEN 'Unknown' ELSE CODE_GENDER END AS gender,
    FLAG_OWN_CAR = 'Y' AS owns_car,
    FLAG_OWN_REALTY = 'Y' AS owns_realty,
    CAST(CNT_CHILDREN AS INTEGER) AS cnt_children,
    CAST(AMT_INCOME_TOTAL AS DOUBLE) AS amt_income_total,
    CAST(AMT_CREDIT AS DOUBLE) AS amt_credit,
    CAST(AMT_ANNUITY AS DOUBLE) AS amt_annuity,
    CAST(AMT_GOODS_PRICE AS DOUBLE) AS amt_goods_price,
    NAME_INCOME_TYPE AS income_type,
    NAME_EDUCATION_TYPE AS education_type,
    NAME_FAMILY_STATUS AS family_status,
    NAME_HOUSING_TYPE AS housing_type,
    CASE WHEN ORGANIZATION_TYPE = 'XNA' THEN 'Not Applicable / Retired' ELSE ORGANIZATION_TYPE END AS organization_type,
    COALESCE(OCCUPATION_TYPE, 'Unknown') AS occupation_type,
    CAST(REGION_RATING_CLIENT AS INTEGER) AS region_rating_client,
    CAST(REGION_RATING_CLIENT_W_CITY AS INTEGER) AS region_rating_client_w_city,
    ROUND(ABS(DAYS_BIRTH) / 365.25, 2) AS age_years,
    CASE
        WHEN DAYS_EMPLOYED = 365243 THEN NULL
        ELSE ROUND(ABS(DAYS_EMPLOYED) / 365.25, 2)
    END AS employment_years,
    (DAYS_EMPLOYED = 365243) AS is_days_employed_anomaly,
    ROUND(ABS(DAYS_REGISTRATION) / 365.25, 2) AS registration_years,
    ROUND(ABS(DAYS_ID_PUBLISH) / 365.25, 2) AS id_publish_years,
    CAST(AMT_ANNUITY AS DOUBLE) / NULLIF(CAST(AMT_INCOME_TOTAL AS DOUBLE), 0) AS annuity_to_income_ratio,
    CAST(AMT_CREDIT AS DOUBLE) / NULLIF(CAST(AMT_INCOME_TOTAL AS DOUBLE), 0) AS credit_to_income_ratio,
    CAST(AMT_CREDIT AS DOUBLE) / NULLIF(CAST(AMT_GOODS_PRICE AS DOUBLE), 0) AS credit_to_goods_ratio,
    CAST(AMT_ANNUITY AS DOUBLE) / NULLIF(CAST(AMT_CREDIT AS DOUBLE), 0) AS annuity_to_credit_ratio,
    CAST(EXT_SOURCE_1 AS DOUBLE) AS ext_source_1,
    CAST(EXT_SOURCE_2 AS DOUBLE) AS ext_source_2,
    CAST(EXT_SOURCE_3 AS DOUBLE) AS ext_source_3,
    (CASE WHEN EXT_SOURCE_1 IS NULL THEN 1 ELSE 0 END
     + CASE WHEN EXT_SOURCE_2 IS NULL THEN 1 ELSE 0 END
     + CASE WHEN EXT_SOURCE_3 IS NULL THEN 1 ELSE 0 END) AS ext_source_missing_cnt,
    (COALESCE(EXT_SOURCE_1, 0) + COALESCE(EXT_SOURCE_2, 0) + COALESCE(EXT_SOURCE_3, 0))
        / NULLIF(
            (CASE WHEN EXT_SOURCE_1 IS NOT NULL THEN 1 ELSE 0 END
             + CASE WHEN EXT_SOURCE_2 IS NOT NULL THEN 1 ELSE 0 END
             + CASE WHEN EXT_SOURCE_3 IS NOT NULL THEN 1 ELSE 0 END),
            0
        ) AS ext_source_mean,
    CAST(OBS_30_CNT_SOCIAL_CIRCLE AS DOUBLE) AS obs_30_cnt_social_circle,
    CAST(DEF_30_CNT_SOCIAL_CIRCLE AS DOUBLE) AS def_30_cnt_social_circle,
    CAST(AMT_REQ_CREDIT_BUREAU_YEAR AS DOUBLE) AS amt_req_credit_bureau_year
FROM raw.application_test;

-- 3. Staging: External Credit Bureau
CREATE OR REPLACE VIEW staging.stg_bureau AS
SELECT
    CAST(SK_ID_CURR AS BIGINT) AS sk_id_curr,
    CAST(SK_ID_BUREAU AS BIGINT) AS sk_id_bureau,
    CREDIT_ACTIVE AS credit_active,
    (CREDIT_ACTIVE = 'Active') AS is_active_credit,
    CREDIT_TYPE AS credit_type,
    CAST(DAYS_CREDIT AS INTEGER) AS days_credit,
    CAST(CREDIT_DAY_OVERDUE AS INTEGER) AS credit_day_overdue,
    (CREDIT_DAY_OVERDUE > 0) AS is_overdue,
    CAST(AMT_CREDIT_SUM AS DOUBLE) AS amt_credit_sum,
    CAST(AMT_CREDIT_SUM_DEBT AS DOUBLE) AS amt_credit_sum_debt,
    CAST(AMT_CREDIT_SUM_OVERDUE AS DOUBLE) AS amt_credit_sum_overdue,
    CAST(AMT_CREDIT_MAX_OVERDUE AS DOUBLE) AS amt_credit_max_overdue
FROM raw.bureau;

-- 4. Staging: Bureau Balance (filters out 43,041 orphan SK_ID_BUREAU caught in Phase 4 DQ-07)
CREATE OR REPLACE VIEW staging.stg_bureau_balance AS
SELECT
    CAST(bb.SK_ID_BUREAU AS BIGINT) AS sk_id_bureau,
    CAST(b.SK_ID_CURR AS BIGINT) AS sk_id_curr,
    CAST(bb.MONTHS_BALANCE AS INTEGER) AS months_balance,
    bb.STATUS AS status,
    (bb.STATUS IN ('1', '2', '3', '4', '5')) AS is_dpd_month,
    (bb.STATUS IN ('2', '3', '4', '5')) AS is_severe_dpd_month
FROM raw.bureau_balance bb
INNER JOIN raw.bureau b
    ON bb.SK_ID_BUREAU = b.SK_ID_BUREAU;

-- 5. Staging: Previous Applications (quarantines 365243 date sentinels)
CREATE OR REPLACE VIEW staging.stg_previous_application AS
SELECT
    CAST(SK_ID_PREV AS BIGINT) AS sk_id_prev,
    CAST(SK_ID_CURR AS BIGINT) AS sk_id_curr,
    NAME_CONTRACT_TYPE AS contract_type,
    NAME_CONTRACT_STATUS AS contract_status,
    (NAME_CONTRACT_STATUS = 'Approved') AS is_approved,
    (NAME_CONTRACT_STATUS = 'Refused') AS is_refused,
    CAST(AMT_APPLICATION AS DOUBLE) AS amt_application,
    CAST(AMT_CREDIT AS DOUBLE) AS amt_credit,
    CAST(AMT_ANNUITY AS DOUBLE) AS amt_annuity,
    CAST(DAYS_DECISION AS INTEGER) AS days_decision,
    CASE WHEN DAYS_TERMINATION = 365243 THEN NULL ELSE CAST(DAYS_TERMINATION AS INTEGER) END AS days_termination
FROM raw.previous_application;

-- 6. Staging: Installments Payments (correct sign convention for DPD)
CREATE OR REPLACE VIEW staging.stg_installments_payments AS
SELECT
    CAST(SK_ID_PREV AS BIGINT) AS sk_id_prev,
    CAST(SK_ID_CURR AS BIGINT) AS sk_id_curr,
    CAST(NUM_INSTALMENT_VERSION AS INTEGER) AS instalment_version,
    CAST(NUM_INSTALMENT_NUMBER AS INTEGER) AS instalment_number,
    CAST(DAYS_INSTALMENT AS DOUBLE) AS days_instalment,
    CAST(DAYS_ENTRY_PAYMENT AS DOUBLE) AS days_entry_payment,
    CAST(AMT_INSTALMENT AS DOUBLE) AS amt_instalment,
    CAST(AMT_PAYMENT AS DOUBLE) AS amt_payment,
    CASE
        WHEN DAYS_ENTRY_PAYMENT IS NULL THEN NULL
        ELSE GREATEST(DAYS_ENTRY_PAYMENT - DAYS_INSTALMENT, 0.0)
    END AS days_past_due,
    CASE
        WHEN DAYS_ENTRY_PAYMENT IS NULL THEN NULL
        ELSE (DAYS_ENTRY_PAYMENT > DAYS_INSTALMENT)
    END AS is_late_payment,
    CASE
        WHEN AMT_PAYMENT IS NULL THEN NULL
        ELSE (AMT_INSTALMENT - AMT_PAYMENT)
    END AS underpayment_amt,
    CASE
        WHEN AMT_PAYMENT IS NULL THEN NULL
        ELSE (AMT_PAYMENT < AMT_INSTALMENT - 1.0)
    END AS is_underpaid
FROM raw.installments_payments;

-- 7. Staging: POS CASH Balance
CREATE OR REPLACE VIEW staging.stg_pos_cash_balance AS
SELECT
    CAST(SK_ID_PREV AS BIGINT) AS sk_id_prev,
    CAST(SK_ID_CURR AS BIGINT) AS sk_id_curr,
    CAST(MONTHS_BALANCE AS INTEGER) AS months_balance,
    CAST(CNT_INSTALMENT AS DOUBLE) AS cnt_instalment,
    CAST(CNT_INSTALMENT_FUTURE AS DOUBLE) AS cnt_instalment_future,
    NAME_CONTRACT_STATUS AS contract_status,
    CAST(SK_DPD AS INTEGER) AS sk_dpd,
    CAST(SK_DPD_DEF AS INTEGER) AS sk_dpd_def
FROM raw.POS_CASH_balance;

-- 8. Staging: Credit Card Balance
CREATE OR REPLACE VIEW staging.stg_credit_card_balance AS
SELECT
    CAST(SK_ID_PREV AS BIGINT) AS sk_id_prev,
    CAST(SK_ID_CURR AS BIGINT) AS sk_id_curr,
    CAST(MONTHS_BALANCE AS INTEGER) AS months_balance,
    CAST(AMT_BALANCE AS DOUBLE) AS amt_balance,
    CAST(AMT_CREDIT_LIMIT_ACTUAL AS DOUBLE) AS amt_credit_limit_actual,
    CAST(AMT_BALANCE AS DOUBLE) / NULLIF(CAST(AMT_CREDIT_LIMIT_ACTUAL AS DOUBLE), 0) AS cc_utilization_ratio,
    CAST(AMT_DRAWINGS_ATM_CURRENT AS DOUBLE) AS amt_drawings_atm_current,
    CAST(SK_DPD AS INTEGER) AS sk_dpd,
    CAST(SK_DPD_DEF AS INTEGER) AS sk_dpd_def
FROM raw.credit_card_balance;
