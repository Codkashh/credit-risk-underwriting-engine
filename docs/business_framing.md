# Phase 1: Business Framing — Alternative Credit Underwriting & Portfolio Risk Engine

## 1. Executive Problem Statement
Retail lenders, NBFCs, and digital lending fintechs face an asymmetric underwriting problem when serving **new-to-credit (NTC)** and **thin-file** borrowers (applicants with limited or no traditional credit bureau history):

* **False Negatives (Approving a Defaulter — Credit Loss):** Every defaulted loan loses a large fraction of principal (typically 50%–70% Loss Given Default after collection costs), wiping out the interest profit earned from 4–6 performing loans.
* **False Positives (Rejecting a Good Borrower — Opportunity Cost):** Overly conservative rules reject creditworthy thin-file borrowers, depressing loan disbursal growth, customer acquisition ROI, and market share.

Traditional rule-based scorecards rely heavily on static demographics or single-bureau scores and underutilize rich behavioral history (prior loan refusals, installment payment delays, POS/cash loan status transitions, and credit card utilization).

### The One Decision This Project Drives
> **Set optimal Probability-of-Default (PD) risk tiers and cutoff thresholds** to route every incoming loan application into **Auto-Approve**, **Manual Underwriting Review**, or **Decline (with SHAP adverse-action reasons)**—maximizing **Net Risk-Adjusted Contribution** while holding portfolio default risk within risk-appetite limits.

---

## 2. Stakeholder Map & Real-World Tensions

| Stakeholder | Primary Goal | Core KPIs Owned | Natural Tension / Trade-Off |
|---|---|---|---|
| **Chief Risk Officer (CRO)** | Protect capital and keep non-performing assets (NPAs) below board limits | Portfolio Default Rate, Expected Credit Loss (ECL), KS-Statistic, PSI Drift | Prefers stricter cutoffs; pushes back against aggressive approval targets |
| **Product & Growth Lead** | Grow loan disbursal book and keep instant-approval UX fast | Approval Rate (%), Disbursed Principal (EAD), Straight-Through Processing (Auto-Approve %) | Wants faster approvals and higher volume; dislikes friction from manual reviews |
| **Head of Credit Operations** | Keep underwriting SLA fast and manual-review team within headcount capacity | Manual Review Queue Volume, Cost per Review, Turnaround Time (TAT) | Cannot manually review >10–15% of incoming volume without blowing up OPEX and TAT |

---

## 3. KPI Tree

```mermaid
flowchart TD
    A["North Star: Net Risk-Adjusted Contribution (NRAC)"] --> B["Expected Interest Revenue"]
    A --> C["Expected Credit Loss (ECL)"]
    A --> D["Operational Underwriting Cost"]

    B --> B1["Approved Loan Volume"]
    B --> B2["Average Loan Principal (AMT_CREDIT)"]
    B --> B3["Net Interest Yield (%) on Performing Loans"]

    C --> C1["Probability of Default (Calibrated PD)"]
    C --> C2["Loss Given Default (LGD %)"]
    C --> C3["Exposure at Default (EAD = AMT_CREDIT)"]

    C1 --> E1["Internal Repayment Behavior (Installment DPD, POS/CC History)"]
    C1 --> E2["External Bureau Exposure (Active Debt, Overdue Ratio)"]
    C1 --> E3["Applicant Affordability (Annuity-to-Income, Credit-to-Income)"]

    D --> D1["Manual Review Queue Share (%)"]
    D --> D2["Unit Cost per Manual Review"]
```

---

## 4. Target Underwriting Decision Framework (Operational Policy)

Rather than a naive binary `0/1` cutoff, model predictions (`calibrated_pd`) map directly to an actionable credit policy:

| Risk Tier | Illustrative PD Band *(tuned in Phase 10)* | Operational Action | Business Rationale |
|---|---|---|---|
| **Tier 1: Prime** | `< 4%` | **Auto-Approve** (Standard Rate) | High confidence; maximize instant-approval UX |
| **Tier 2: Near-Prime** | `4% – 8%` | **Auto-Approve** (Risk-Based Pricing) | Profitable at slight yield premium; keep STP high |
| **Tier 3: Borderline / Thin-File** | `8% – 15%` | **Manual Underwriting Queue** (Income/Doc Verification) | High uncertainty; human review + extra verification prevents both bad defaults and good-customer rejections |
| **Tier 4: High Risk** | `15% – 25%` | **Auto-Decline** (or Secured/Lower-Ticket Counter-Offer) | Expected loss exceeds interest yield |
| **Tier 5: Severe Risk** | `> 25%` | **Auto-Decline** + Top 3 SHAP Adverse-Action Codes | Unacceptable credit risk; explainable rejection for regulatory audit |

---

## 5. Project Success Criteria

1. **Analytics Engineering Criteria:**
   * All 7 raw tables (~58M+ rows) ingested idempotently into DuckDB + Parquet within a strict **4 GB RAM cap** (8 GB Windows machine).
   * Exact grain integrity (`COUNT(*) = 307,511` on `fct_loan_applications`; zero one-to-many fan-out; non-overlapping SCD Type 2 windows).
   * 100% passing Pandera + `pytest` data-quality checks in GitHub Actions CI.
2. **Statistical & ML Criteria:**
   * All major risk-driver claims backed by hypothesis tests, effect sizes, and 95% confidence intervals (not raw p-values alone).
   * Calibrated LightGBM/XGBoost model outperforms Logistic Regression baseline on **PR-AUC**, **KS-Statistic**, **Brier Score**, and **Simulated ECL** on a locked holdout set with zero leakage.
3. **Business Decision Criteria:**
   * Demonstrate a **positive Net Risk-Adjusted Contribution lift** and **measurable ECL reduction** vs. a flat baseline scorecard at an equivalent approval rate (e.g., 75%–85%), interactive in Power BI via What-If sliders.

---

## 6. Explicit Commercial Assumptions & Dataset Honesty Box

> [!IMPORTANT]
> **Transparency & Portfolio Rigor:** The Home Credit dataset does not include actual lender interest rates, recovery rates, or operational staffing costs. Any financial ROI or Expected Credit Loss (ECL) numbers in this project are **policy simulations** built on explicit, configurable assumptions (and exposed as What-If parameters in Power BI).

### Illustrative Policy Simulation Assumptions
* **Exposure at Default (EAD):** `AMT_CREDIT` (loan principal).
* **Loss Given Default (LGD):** **60%** default assumption (unsecured retail consumer loans typically recover 30%–45% net of collection costs; adjustable 40%–80% in Power BI).
* **Net Performing Yield (over effective loan life):** **16%** of `AMT_CREDIT` for non-defaulting loans (representing net interest margin minus cost of funds; adjustable 10%–25% in Power BI).
* **Manual Underwriting Cost:** **500 currency units** per manually reviewed application (scaled to dataset currency magnitude; adjustable in Power BI).
* **Manual Review Capacity Cap:** Maximum **15%** of total application volume routed to human underwriters.

### Dataset Scope & Honest Limitations
1. **Static Historical Archive:** Data comes from the real-world Home Credit Group competition archive (`application_train.csv` + 6 relational history tables). It is **not** Indian UPI/NBFC data, though the thin-file consumer lending mechanics map directly to Indian NBFC/fintech underwriting.
2. **No Calendar Dates:** Time columns (`DAYS_BIRTH`, `DAYS_DECISION`, `MONTHS_BALANCE`) are negative integers relative to each application date. Because absolute calendar dates are absent, true macroeconomic out-of-time validation is not possible; validation uses a locked stratified holdout + strict history-cutoff hygiene.
3. **Currency Units:** Monetary fields (`AMT_CREDIT`, `AMT_INCOME_TOTAL`, `AMT_ANNUITY`) are in original anonymized currency units, not INR. All ratios, percentages, and relative loss reductions remain scale-invariant and valid.
