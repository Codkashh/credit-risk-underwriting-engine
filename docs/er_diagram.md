# Phase 5: Warehouse ER Diagram (Star Schema + SCD Type 2)

```mermaid
erDiagram
    DIM_APPLICANT_PROFILE ||--|| FCT_LOAN_APPLICATIONS : "sk_id_curr (1:1)"
    DIM_CONTRACT_TYPE ||--o{ FCT_LOAN_APPLICATIONS : "contract_type_key (1:N)"
    DIM_APPLICANT_PROFILE ||--o{ DIM_CREDIT_ACCOUNT_STATUS_SCD2 : "sk_id_curr (1:N)"
    FCT_LOAN_APPLICATIONS ||--o{ FCT_INSTALLMENT_VINTAGE_MONTHLY : "target (aggregated)"

    FCT_LOAN_APPLICATIONS {
        BIGINT sk_id_curr PK
        INTEGER contract_type_key FK
        INTEGER target
        DOUBLE amt_income_total
        DOUBLE amt_credit
        DOUBLE amt_annuity
        DOUBLE annuity_to_income_ratio
        DOUBLE ext_source_mean
        DOUBLE bureau_active_debt_utilization
        DOUBLE prev_app_refusal_rate
        DOUBLE inst_late_payment_rate
        DOUBLE inst_late_rate_last_12m
        DOUBLE cc_avg_utilization
    }

    DIM_APPLICANT_PROFILE {
        BIGINT sk_id_curr PK
        VARCHAR gender
        DOUBLE age_years
        VARCHAR age_band
        DOUBLE employment_years
        BOOLEAN is_days_employed_anomaly
        VARCHAR income_type
        VARCHAR education_type
        VARCHAR credit_file_depth
    }

    DIM_CONTRACT_TYPE {
        INTEGER contract_type_key PK
        VARCHAR contract_type
    }

    DIM_CREDIT_ACCOUNT_STATUS_SCD2 {
        BIGINT scd2_key PK
        BIGINT sk_id_prev
        BIGINT sk_id_curr FK
        VARCHAR contract_status
        INTEGER valid_from_month
        INTEGER valid_to_month
        INTEGER observed_months
        BOOLEAN is_current
    }

    FCT_INSTALLMENT_VINTAGE_MONTHLY {
        INTEGER loan_tenure_month PK
        INTEGER current_loan_default_flag PK
        BIGINT total_installments
        BIGINT late_installments
        DOUBLE late_payment_rate
        DOUBLE avg_dpd
    }
```
