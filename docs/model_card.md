# Phase 9: Credit Risk Model Card (Honest, Leakage-Free Evaluation)

## 1. Validation Design & Honest Limitations
* **Split Strategy:** Locked **80/20 Stratified Holdout** (`246,008` train / `61,503` holdout, `random_state=42`). All scalers, imputers, and isotonic probability calibrators were fit strictly inside the training fold.
* **Honest Dataset Limitation:** Home Credit provides relative negative day offsets (`DAYS_BIRTH`, `DAYS_DECISION`) without absolute calendar timestamps. True macroeconomic out-of-time validation is therefore impossible on this static archive; strict history-cutoff hygiene and PSI drift testing against the unseen 48,744-row test set are used instead.

## 2. Holdout Benchmark: Baseline vs. Calibrated LightGBM (`N = 61,503`)

| Model | ROC-AUC | PR-AUC (Baseline = 0.0807) | KS-Statistic (BFSI Std) | Brier Score (Lower = Better) |
|---|---:|---:|---:|---:|
| **Baseline: Logistic Regression** | 0.7722 | 0.2567 | 0.4119 | 0.06705 |
| **Advanced: Calibrated LightGBM** | **0.7886** | **0.2837** | **0.4306** | **0.06571** |

* **Lift over Baseline:** Calibrated LightGBM improves ROC-AUC by **`+0.0164`**, PR-AUC by **`+0.0270`**, and KS-Statistic by **`+0.0187`**, while maintaining tight probability calibration (`Brier = 0.06571`).

## 3. Model Drift Check — Population Stability Index (PSI)
* **Holdout (`61,503`) vs. Unseen Kaggle Test (`48,744`):** **Score PSI = `0.00488` → `STABLE (<0.10)`**
* Confirms feature pipeline and score distribution generalize cleanly with zero pipeline drift.

## 4. Top 5 Global SHAP Drivers (`docs/charts/05_shap_global_importance.png`)
1. `ext_source_mean` (mean |SHAP| = `0.4457`)
2. `prev_app_credit_to_applied_ratio` (mean |SHAP| = `0.1091`)
3. `annuity_to_credit_ratio` (mean |SHAP| = `0.1075`)
4. `gender` (mean |SHAP| = `0.1075`) — **Fairness Governance Flag:** `gender` is a protected attribute; in regulated Indian BFSI / RBI production scorecards, protected attributes must be excluded and audited for disparate impact before deployment.
5. `credit_to_goods_ratio` (mean |SHAP| = `0.1019`)
