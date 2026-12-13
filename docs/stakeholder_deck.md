# Phase 14: 5-Slide Stakeholder Deck Blueprint

Copy-paste these 5 slides directly into PowerPoint or Google Slides, attaching the exact charts from `docs/charts/` and screenshots from `dashboards/`.

---

## Slide 1: The Thin-File Credit Underwriting Problem
* **Headline:** Serving New-to-Credit Borrowers Without Bleeding Credit Losses
* **3 Bullets:**
  * Portfolio baseline default rate is **8.07%** (`24,825` defaults across `307,511` loans).
  * Every default loses ~60% of principal (LGD), wiping out interest margin from 4–6 good loans.
  * **Core Decision:** Replace flat rules with calibrated **Auto-Approve / Manual Review / Decline** PD tiers.
* **Visual:** KPI Tree diagram from `docs/business_framing.md`.

## Slide 2: What Actually Drives Default? (58.5M-Row Evidence)
* **Headline:** Multi-Table Behavioral Signals Outperform Static Demographics
* **3 Bullets:**
  * Engineered `ext_source_mean` is #1 driver (**IV = `0.6083`**, separating D1 `22.93%` vs. D10 `2.04%` default).
  * Prior refusals (`>25%` refused = **`1.74x`** default risk) & recent 12m late installments (`13.98%` default) expose hidden stress.
  * Statistical rigor avoided the large-N trap: `annuity_to_income_ratio` has `p < 1e-23` yet negligible effect size (`Cohen's d = +0.052`).
* **Visual:** `docs/charts/01_information_value_ranking.png` + `docs/charts/03_behavioral_drivers.png`.

## Slide 3: Calibrated LightGBM Model & Governance Proof
* **Headline:** Strong Risk Separation (`KS = 43.06%`) With Zero Drift (`PSI = 0.0049`)
* **3 Bullets:**
  * Outperforms Logistic Regression baseline on locked `61,503`-row holdout (`ROC-AUC: 0.7886 vs. 0.7722`; `PR-AUC: 0.2837 vs. 0.2567`).
  * Isotonic calibration aligns predicted PD tightly to observed default (`Brier = 0.06571`), making ECL math trustworthy.
  * Unseen `48,744`-row test check confirms **`PSI = 0.00488` (Stable)**.
* **Visual:** `docs/charts/06_calibration_and_ecl_curve.png` + `docs/charts/05_shap_global_importance.png`.

## Slide 4: 3-Tier Operational Policy & ROI Frontier
* **Headline:** Cut Credit Losses by **53.4%** at 80% Approval — While Growing Net Profit
* **3 Bullets:**
  * **Auto-Approve (`<8%` PD, 67.5% vol):** Instant UX; low observed default (`1.91%–5.86%`).
  * **Manual Review (`8%–15%` PD, 17.3% vol):** Protects thin-file growth with doc verification.
  * **Auto-Decline (`>15%` PD, 15.3% vol):** Eliminates Tier 5 (`36.97%` default, `-176.6M` negative NRAC).
* **Visual:** Power BI Page 3 What-If Simulator screenshot (`dashboards/page3_simulator.png`).

## Slide 5: Rollout Plan, Fairness Governance & Risks
* **Headline:** Safe 90-Day Rollout Backed by A/B Power Analysis & RBI Fairness Controls
* **3 Bullets:**
  * **Fairness Gate:** Remove/audit `gender` (#4 SHAP driver) before live production deployment.
  * **Live A/B Sizing:** `3,156` applications per arm (`6,312` total) required for 80% statistical power.
  * **Continuous Observability:** Automated Pandera/pytest CI + monthly PSI drift & vintage delinquency alerts.
* **Visual:** 30-60-90 Day timeline bar.
