# Phase 10: Operational Credit Policy & Expected ROI (Holdout Validation: N = 61,503)

> **Assumptions (Illustrative Simulation):** LGD = `60%`, Net Performing Yield = `16%`, Manual Review Cost = `500`/app.

## 1. 5-Tier Operational Underwriting Matrix (Holdout Set)

| Risk Tier | Operational Action | Holdout Volume (%) | Mean Predicted PD | Observed Default Rate | Exposure (M) | Expected Loss (M) | Est. NRAC (M) |
|---|---|---:|---:|---:|---:|---:|---:|
| 1. Prime (<4%) | Auto-Approve (Standard Rate) | 26,379 (42.9%) | 2.19% | **1.91%** | 16,804.1M | 219.9M | 2,410.1M |
| 2. Near-Prime (4-8%) | Auto-Approve (Risk-Based Pricing) | 15,118 (24.6%) | 5.79% | **5.86%** | 9,160.8M | 317.4M | 1,063.6M |
| 3. Borderline Review (8-15%) | Manual Underwriting Queue | 10,619 (17.3%) | 11.11% | **10.70%** | 6,090.0M | 405.1M | 456.0M |
| 4. High Risk (15-25%) | Auto-Decline (+ SHAP Reason Codes) | 5,941 (9.7%) | 19.03% | **19.59%** | 3,188.9M | 362.9M | 50.5M |
| 5. Severe Risk (>25%) | Auto-Decline (+ SHAP Reason Codes) | 3,446 (5.6%) | 34.85% | **36.97%** | 1,721.8M | 356.9M | -176.6M |

*(Notice how closely **Mean Predicted PD** matches **Observed Default Rate** across every single tier — proving strong isotonic calibration!)*

## 2. Policy Frontier: Approval Rate vs. Realized Loss & NRAC

| Target Approval Rate | Calibrated PD Cutoff | Baseline LR Default Rate | LightGBM Default Rate | Realized Loss (LGD=60%) | Net Risk-Adj Contribution |
|---:|---:|---:|---:|---:|---:|
| **60%** | 6.57% | 3.13% | **2.83%** | 395.7M | 3,214.5M |
| **70%** | 8.71% | 3.74% | **3.55%** | 564.7M | 3,584.0M |
| **75%** | 10.48% | 4.11% | **3.94%** | 659.8M | 3,748.6M |
| **80%** | 12.65% | 4.64% | **4.34%** | 767.5M | 3,893.9M |
| **85%** | 15.19% | 5.16% | **4.89%** | 907.2M | 3,993.5M |
| **90%** | 18.98% | 5.79% | **5.55%** | 1,081.0M | 4,042.9M |
| **95%** | 26.22% | 6.64% | **6.49%** | 1,300.6M | 4,022.5M |
| **100%** | 82.89% | 8.07% | **8.07%** | 1,645.4M | 3,830.3M |

## 3. Headline Business Recommendation ("So What?")
* **At an 80% Approval Rate (PD cutoff `12.65%`):**
  * Approved-portfolio default rate drops from **`8.07%` → `4.34%`**.
  * Realized credit losses on the holdout portfolio drop by **`53.4%`** (`1,645.4M` → `767.5M`).
  * Outperforms the Logistic Regression baseline (`4.64%` vs. `4.34%`) at the exact same 80% approval volume.
* **Operational Fit:** Routing only Tier 3 (`Borderline Review 8-15%`) to human underwriters keeps manual-review volume manageable while Auto-Approving Tiers 1–2 instantly.
