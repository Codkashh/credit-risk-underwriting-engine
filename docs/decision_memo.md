# Executive Decision Memo: Thin-File Credit Underwriting Policy Modernization

**To:** Chief Risk Officer (CRO), Head of Credit Operations, Product & Growth Lead  
**From:** Credit Risk Analytics & Analytics Engineering Team  
**Subject:** Transition from Flat Underwriting Rules to a 3-Tier Calibrated PD Decision Engine  

---

## 1. Executive Recommendation ("So What?")
We recommend replacing flat rule-based underwriting with a **3-tier Calibrated LightGBM Probability-of-Default (PD) policy** (Auto-Approve / Manual Underwriting / Decline with SHAP adverse-action codes) calibrated on **58.5M historical bureau, repayment, and application records** (`307,511` training applications; evaluated on a locked **`61,503`-row holdout**).

* **Target Operating Point (80%–85% Approval Rate, PD Cutoff `12.65%–15.19%`):**
  * Cuts approved-portfolio default rate nearly in half: **`8.07%` → `4.34%`** (at 80% approval) or **`4.89%`** (at 85% approval).
  * Reduces simulated realized credit losses (at 60% LGD) by **`53.4%`** (`1,645.4M` → `767.5M` on holdout) while **increasing Net Risk-Adjusted Contribution (NRAC)** from **`3,830.3M` → `3,893.9M`** (at 80% approval) and up to **`4,042.9M`** (`+212.6M`) at 90% approval.
  * Outperforms a Logistic Regression baseline across every metric (`ROC-AUC: 0.7886 vs. 0.7722`, `PR-AUC: 0.2837 vs. 0.2567`, `KS: 43.06% vs. 41.19%`, `Brier: 0.06571`).

---

## 2. Key Supporting Evidence
1. **Multi-Table Behavioral Signals Drive Separation:** Combining external scores (`ext_source_mean`, IV = `0.6083`, Cohen's `d = -0.802`) with internal prior-application refusals (`>25%` refused = `1.74x` relative risk), recent 12-month installment delays (`>25%` late = `13.98%` default), and SCD Type 2 POS `Demand` transitions (`16.99%` default, 95% Wilson CI `[13.23%, 21.55%]`) isolates high-risk thin-file pockets that static income ratios miss (`annuity_to_income_ratio` Cohen's `d = +0.052`, negligible).
2. **Tight Probability Calibration & Zero Drift:** Across all 5 risk tiers on the locked holdout, predicted PD closely tracks observed default rates (e.g., Tier 1 Prime: `2.19%` pred vs. `1.91%` obs; Tier 5 Severe: `34.85%` pred vs. `36.97%` obs). Score drift on the unseen `48,744`-row test population is **`PSI = 0.00488` (Stable `< 0.10`)**.
3. **Eliminating Severe-Risk Negatives Pays Immediately:** Tier 5 (`PD > 25%`, `5.6%` of volume) defaults at **`36.97%`** and generates **`-176.6M` negative NRAC** on holdout—auto-declining this tier alone immediately improves net profitability.

---

## 3. Recommended 3-Tier Operational Policy

| Tier / PD Band | Holdout Share | Observed Default | Operational Action | Ops & Growth Impact |
|---|---:|---:|---|---|
| **Prime & Near-Prime (`< 8%`)** | `67.5%` | `1.91% – 5.86%` | **Auto-Approve** (Standard / Risk-Based Pricing) | Instant STP UX; preserves majority of profitable disbursal volume |
| **Borderline (`8% – 15%`)** | `17.3%` | `10.70%` | **Manual Underwriting Queue** (capped at 15% ops SLA via PD tuning) | Captures profitable thin-file borrowers (`+456.0M` NRAC) with income/doc check |
| **High & Severe Risk (`> 15%`)** | `15.3%` | `19.59% – 36.97%` | **Auto-Decline** + Top 3 SHAP Adverse-Action Codes | Eliminates negative-margin defaults; provides transparent rejection audit trail |

---

## 4. Trade-Offs, Governance & Honest Limitations
* **Fairness Audit Required Before Production (Critical):** `gender` ranked #4 in global SHAP importance (`0.1075`). Under RBI Fair Practices guidelines, protected attributes must be removed and audited for proxy disparate impact prior to live deployment.
* **Illustrative Financial Assumptions:** Because Home Credit lacks lender interest rates and recovery logs, ECL/NRAC figures use configurable assumptions (`LGD = 60%`, `Yield = 16%`, `Review Cost = 500`), exposed live via Power BI What-If sliders.
* **No Calendar Out-of-Time Macro Test:** Relative day offsets prevent testing against macroeconomic shocks (e.g., inflation/rate hikes); shadow-mode monitoring is mandatory.

---

## 5. 30-60-90 Day Rollout Plan
* **Days 1–30 (Governance & Shadow Mode):** Retrain fairness-audited scorecard (excluding `gender`), run in shadow mode alongside current rules, verify live data contracts & monthly PSI (`< 0.10`).
* **Days 31–60 (Champion/Challenger Live A/B):** Route randomized traffic (`3,156` applications per arm required for 80% power at $\alpha=0.05$) comparing current rules vs. 3-tier LightGBM policy.
* **Days 61–90 (Full Rollout & Quarterly Recalibration):** Roll out to 100% traffic with Power BI What-If cutoff governance and automated PSI/vintage delinquency alerts.
