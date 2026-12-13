# Phase 13: Power BI Enterprise Risk Cockpit — Build Guide & DAX Library

All heavy 58.5M-row aggregations are already materialized in `data/marts/*.parquet` (**~35.6 MB total** for the 5 core Power BI tables), keeping Power BI Desktop fast (<500ms visual render) on 8 GB RAM.

---

## 1. Tables to Import (`Get Data -> Parquet`)
Load these 5 files from `data/marts/`:
1. `fct_loan_applications.parquet` (307,511 rows)
2. `mart_scored_applications.parquet` (307,511 rows — clean out-of-fold calibrated PD, tiers, ECL, NRAC)
3. `dim_applicant_profile.parquet` (307,511 rows — demographics, `age_band`, `credit_file_depth`, `region_rating_client`)
4. `dim_contract_type.parquet` (2 rows)
5. `fct_installment_vintage_monthly.parquet` (72 rows — 36-month repayment vintage curve)

> **Performance Tip (8 GB RAM):** Turn OFF `File -> Options -> Current File -> Data Load -> Auto Date/Time` immediately!

---

## 2. Semantic Model Relationships (Star Schema)
* `dim_applicant_profile[sk_id_curr]` `1 <-> 1` `fct_loan_applications[sk_id_curr]` (Single direction: `dim_applicant_profile` filters `fct_loan_applications`)
* `dim_applicant_profile[sk_id_curr]` `1 <-> 1` `mart_scored_applications[sk_id_curr]` (Single direction: `dim_applicant_profile` filters `mart_scored_applications`)
* `dim_contract_type[contract_type_key]` `1 -> *` `fct_loan_applications[contract_type_key]` (Single direction)
* `fct_installment_vintage_monthly` stands alone for Page 2 vintage curve visuals.
* **Hide** all foreign keys (`sk_id_curr` on fact tables, `contract_type_key`) in Report View.

---

## 3. What-If Parameters (`Modeling -> New Parameter -> Numeric Range`)
Create 3 interactive sliders:
1. **`PD Cutoff`** — Decimal | Min `0.02` | Max `0.35` | Increment `0.01` | Default `0.13`
2. **`LGD Assumption`** — Decimal | Min `0.40` | Max `0.80` | Increment `0.05` | Default `0.60`
3. **`Net Yield Assumption`** — Decimal | Min `0.10` | Max `0.25` | Increment `0.01` | Default `0.16`

---

## 4. Enterprise DAX Measures (Create a dedicated `_Measures` table)

```dax
// --- Core Portfolio KPIs ---
Total Applications = COUNTROWS(mart_scored_applications)

Total Defaults = SUM(mart_scored_applications[target])

Observed Default Rate % =
DIVIDE([Total Defaults], [Total Applications], 0)

Total Exposure (M) =
DIVIDE(SUM(mart_scored_applications[amt_credit]), 1000000, 0)

Manual Review Queue % =
VAR ReviewApps =
    CALCULATE(
        COUNTROWS(mart_scored_applications),
        mart_scored_applications[recommended_action] = "Manual Underwriting Queue"
    )
RETURN
    DIVIDE(ReviewApps, [Total Applications], 0)

// --- Live What-If Policy Simulator Measures ---
Approved Applications (Sim) =
VAR Cutoff = 'PD Cutoff'[PD Cutoff Value]
RETURN
    CALCULATE(
        COUNTROWS(mart_scored_applications),
        mart_scored_applications[calibrated_pd] <= Cutoff
    )

Approval Rate % (Sim) =
DIVIDE([Approved Applications (Sim)], [Total Applications], 0)

Approved Default Rate % (Sim) =
VAR Cutoff = 'PD Cutoff'[PD Cutoff Value]
VAR ApprovedDefaults =
    CALCULATE(
        SUM(mart_scored_applications[target]),
        mart_scored_applications[calibrated_pd] <= Cutoff
    )
RETURN
    DIVIDE(ApprovedDefaults, [Approved Applications (Sim)], 0)

Simulated ECL (M) =
VAR Cutoff = 'PD Cutoff'[PD Cutoff Value]
VAR LGD = 'LGD Assumption'[LGD Assumption Value]
RETURN
    DIVIDE(
        SUMX(
            FILTER(mart_scored_applications, mart_scored_applications[calibrated_pd] <= Cutoff),
            mart_scored_applications[calibrated_pd] * LGD * mart_scored_applications[amt_credit]
        ),
        1000000,
        0
    )

Baseline Realized Loss 100% (M) =
VAR LGD = 'LGD Assumption'[LGD Assumption Value]
RETURN
    DIVIDE(
        SUMX(mart_scored_applications, mart_scored_applications[target] * LGD * mart_scored_applications[amt_credit]),
        1000000,
        0
    )

Simulated Realized Loss (M) =
VAR Cutoff = 'PD Cutoff'[PD Cutoff Value]
VAR LGD = 'LGD Assumption'[LGD Assumption Value]
RETURN
    DIVIDE(
        SUMX(
            FILTER(mart_scored_applications, mart_scored_applications[calibrated_pd] <= Cutoff),
            mart_scored_applications[target] * LGD * mart_scored_applications[amt_credit]
        ),
        1000000,
        0
    )

Loss Reduction vs Baseline % =
DIVIDE(
    [Baseline Realized Loss 100% (M)] - [Simulated Realized Loss (M)],
    [Baseline Realized Loss 100% (M)],
    0
)

Simulated NRAC (M) =
VAR Cutoff = 'PD Cutoff'[PD Cutoff Value]
VAR LGD = 'LGD Assumption'[LGD Assumption Value]
VAR Yield = 'Net Yield Assumption'[Net Yield Assumption Value]
RETURN
    DIVIDE(
        SUMX(
            FILTER(mart_scored_applications, mart_scored_applications[calibrated_pd] <= Cutoff),
            ((1 - mart_scored_applications[calibrated_pd]) * Yield * mart_scored_applications[amt_credit])
                - (mart_scored_applications[calibrated_pd] * LGD * mart_scored_applications[amt_credit])
                - mart_scored_applications[manual_review_cost]
        ),
        1000000,
        0
    )

// --- Vintage Running Average (Page 2) ---
Vintage Cum Avg Late Rate % =
VAR CurrentMonth = MAX(fct_installment_vintage_monthly[loan_tenure_month])
RETURN
    CALCULATE(
        AVERAGE(fct_installment_vintage_monthly[late_payment_rate]),
        FILTER(
            ALLSELECTED(fct_installment_vintage_monthly[loan_tenure_month]),
            fct_installment_vintage_monthly[loan_tenure_month] <= CurrentMonth
        )
    )
```

---

## 5. Row-Level Security (RLS) (`Modeling -> Manage Roles`)
Create 2 roles and verify via **View as**:
1. **`Subprime_Underwriter_Role`**: Filter on `mart_scored_applications` -> `[risk_tier] = "3. Borderline Review (8-15%)"`
2. **`High_Risk_Region_Manager`**: Filter on `dim_applicant_profile` -> `[region_rating_client] = 3`

---

## 6. Exact 3-Page Layout Blueprint

* **Page 1 — Executive Risk Summary:**
  * Top KPI Cards: `Total Applications`, `Observed Default Rate %`, `Approval Rate % (Sim)`, `Loss Reduction vs Baseline %`, `Simulated NRAC (M)`.
  * Slicers: `is_holdout` (default to `True` for strict holdout view!), `credit_file_depth`, `contract_type`.
  * Visual 1: Clustered Column + Line Chart — `risk_tier` on X-axis, `Total Applications` (bars) + `Observed Default Rate %` (line).
  * Visual 2: Stacked Bar — `recommended_action` breakdown by `credit_file_depth`.
  * Visual 3: Clean Matrix — 5 Risk Tiers with `Applications`, `Avg Calibrated PD`, `Observed Default %`, `Expected Loss (M)`, `NRAC (M)`.

* **Page 2 — Portfolio, Bureau & Vintage Deep-Dive:**
  * Visual 1: Line Chart — `loan_tenure_month` (1–36) vs. `late_payment_rate` split by `current_loan_default_flag` (0 vs. 1).
  * Visual 2: Heatmap Matrix — `age_band` × `credit_file_depth` colored by `Observed Default Rate %`.
  * Visual 3: Bar Chart — `primary_risk_reason` ranked by `Observed Default Rate %`.
  * Visual 4: Bar Chart — `education_type` & `income_type` default comparison.

* **Page 3 — ML PD Model & Live What-If Policy Simulator:**
  * Left Panel: The 3 interactive sliders (`PD Cutoff`, `LGD Assumption`, `Net Yield Assumption`) + `is_holdout` toggle.
  * Top Dynamic Cards: `Approval Rate % (Sim)`, `Approved Default Rate % (Sim)`, `Simulated Realized Loss (M)`, `Loss Reduction vs Baseline %`, `Simulated NRAC (M)`.
  * Visual 1: Embedded/imported Calibration & SHAP summary visual (`docs/charts/05_shap_global_importance.png`) + Table of High-Risk Flagged Applications (`sk_id_curr`, `calibrated_pd`, `amt_credit`, `recommended_action`, `primary_risk_reason`) ready for Credit Ops export!

---

## 7. Performance Tuning & Refresh Strategy
* **Performance Analyzer (`Optimize -> Performance Analyzer`):** Start recording, refresh visuals, verify every visual renders in **`< 500ms`** (screenshot this for your GitHub README!).
* **Refresh Strategy:** Locally, `python src/pipeline.py --with-ml` regenerates `data/marts/*.parquet` -> click **Refresh** in Power BI Desktop. In enterprise production, Parquet marts land in Azure Data Lake / OneLake or Snowflake and refresh via Power BI Service Scheduled Refresh / DirectLake.
