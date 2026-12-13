# Alternative Credit Underwriting & Portfolio Risk Engine

![CI Status](https://img.shields.io/badge/CI-ruff%20%2B%20pytest%20passing-brightgreen)
![Warehouse](https://img.shields.io/badge/Warehouse-DuckDB%20%2B%20ZSTD%20Parquet-blue)
![Scale](https://img.shields.io/badge/Scale-58.5M%20Rows%20on%208GB%20RAM-orange)
![ML](https://img.shields.io/badge/Model-Calibrated%20LightGBM%20%2B%20SHAP-purple)

End-to-end **Analytics Engineering, Credit Risk Analytics, and Cost-Sensitive ML** project built on the real-world 7-table **Home Credit Default Risk** dataset (**58,489,893 rows** across 8 raw files), engineered to run locally within an **8 GB RAM** constraint using **DuckDB + Parquet**, **Pandera**, **LightGBM + SHAP**, **GitHub Actions CI**, and **Power BI**.

---

## Executive Headline Results (Verified on Locked `61,503`-Row Holdout)

| Metric / Engineering Milestone | Verified Result | Business / Technical Significance |
|---|---:|---|
| **Raw Scale & Compression** | **58.49M rows** (`2.56 GB` → `531 MB`, **4.82x**) | Ingested in `69s` via idempotent DuckDB streaming within `4 GB` RAM cap |
| **Data Quality Catch (`DQ-07`)** | **43,041 orphan keys (`5.27%`)** | Caught in `bureau_balance → bureau` via automated Pandera + DuckDB `pytest` gate (`8.06s`) |
| **SQL Optimization (`EXPLAIN ANALYZE`)** | **`1.65x` faster (`39.3%` lower latency)** | Eliminated 1:N join fan-out bias on `13.6M` installment rows (`0.832s` → `0.505s`) |
| **Star Schema + Authentic SCD Type 2** | **`307,511` exact grain \| `1.72M` SCD2 periods** | Zero fan-out; verified `0` overlapping SCD2 windows across `10M` POS rows |
| **Calibrated LightGBM vs. Baseline LR** | **ROC-AUC `0.7886` \| PR-AUC `0.2837` \| KS `43.06%`** | Beats LR (`AUC 0.7722`, `KS 41.19%`); tight calibration (`Brier = 0.06571`) |
| **Score Drift (Unseen `48.7K` Test)** | **PSI = `0.00488` (Stable `< 0.10`)** | Proves feature pipeline generalizes cleanly with zero drift |
| **Simulated Policy Impact (80% Approval)** | **`53.4%` Credit Loss Reduction** | Default rate drops `8.07% → 4.34%`; Net Risk-Adjusted Contribution rises `3,830.3M → 3,893.9M` |

---

## Architecture

```mermaid
flowchart LR
    A["8 Raw Kaggle CSVs (58.5M rows, 2.56 GB)"] --> B["Idempotent Python Loader (SHA-256 + DuckDB Streaming)"]
    B --> C["ZSTD Parquet Raw Layer (531 MB)"]
    C --> D["Pandera + DuckDB pytest Quality Gate (14 checks)"]
    D --> E["Layered SQL: Staging -> Intermediate -> Star Schema + SCD2"]
    E --> F["Advanced SQL + Stats (IV, Cohen's d, Wilson CI, Power Analysis)"]
    E --> G["Calibrated LightGBM + SHAP + PSI Drift + 5-Tier Action Mart"]
    G --> H["Power BI 3-Page Risk Cockpit (DAX + What-If + RLS)"]
    F --> H
```

---

## Power BI 3-Page Enterprise Risk Cockpit

Built directly on the ZSTD Parquet Star Schema marts (`35.6 MB`), featuring **14 enterprise DAX measures**, **3 live What-If sliders** (`PD Cutoff`, `LGD %`, `Net Yield %`), and **2 Row-Level Security (RLS)** roles. Full DAX library & build blueprint: [`dashboards/powerbi_build_guide.md`](dashboards/powerbi_build_guide.md).

### Page 1: Executive Risk Summary
![Executive Risk Summary](dashboards/page1_exec.png)

### Page 2: Portfolio & 36-Month Repayment Vintage Deep-Dive
![Portfolio and Vintage Deep-Dive](dashboards/page2_deepdive.png)

### Page 3: ML PD Simulator (Live What-If Policy & Credit Ops Action List)
![ML PD Simulator](dashboards/page3_simulator.png)

---

## Key Analytical & ML Visuals

### 1. Top Credit Risk Drivers (Information Value & Global SHAP)
![Information Value Ranking](docs/charts/01_information_value_ranking.png)
![Global SHAP Importance](docs/charts/05_shap_global_importance.png)

### 2. Probability Calibration & Policy Frontier (Approval Rate vs. Default Rate)
![Calibration and Policy Frontier](docs/charts/06_calibration_and_ecl_curve.png)

---

## Honest Limitations & Governance
1. **Static Non-Indian Archive:** Uses the real-world Home Credit Group dataset (not Indian UPI/NBFC logs), though thin-file underwriting mechanics map directly to Indian NBFC/fintech risk operations.
2. **No Calendar Timestamps:** Time columns are relative negative day offsets; true macroeconomic out-of-time validation is impossible on this archive, so validation relies on a locked 80/20 holdout + PSI drift check (`0.00488`).
3. **Illustrative Financial Assumptions:** ECL and NRAC simulations use explicit configurable assumptions (`LGD = 60%`, `Net Yield = 16%`, `Manual Review Cost = 500`), exposed interactively as What-If sliders in Power BI.
4. **Fairness Governance Catch:** `gender` ranked #4 in global SHAP importance; flagged in [`docs/model_card.md`](docs/model_card.md) and [`docs/decision_memo.md`](docs/decision_memo.md) for removal/disparate-impact audit prior to RBI-regulated deployment.

---

## How to Run Locally (Windows / Mac / Linux)

```powershell
# 1. Setup environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Place Kaggle Home Credit CSVs into data/raw/, then run the end-to-end pipeline
python src/pipeline.py --with-ml --simulate-incremental

# 3. Run code linting & automated tests
ruff check src tests
pytest -v
```

---

## Full Project Documentation
* [1-Page Executive Decision Memo](docs/decision_memo.md) | [5-Slide Stakeholder Deck](docs/stakeholder_deck.md)
* [Business Framing & KPI Tree](docs/business_framing.md) | [Metric Dictionary](docs/metric_dictionary.md)
* [ER Diagram (Star Schema + SCD2)](docs/er_diagram.md) | [Warehouse Data Dictionary](docs/data_dictionary.md)
* [Automated Data Quality Report](docs/data_quality_report.md) | [Raw Schema Quirks](docs/raw_schema_quirks.md)
* [Advanced SQL Findings](docs/sql_analytics_findings.md) | [EXPLAIN ANALYZE Optimization Benchmark](docs/sql_optimization_benchmark.md)
* [Decision-Driven EDA & IV](docs/eda_decisions.md) | [Statistical Validation & Power Analysis](docs/statistical_findings.md)
* [ML Model Card & PSI Drift](docs/model_card.md) | [5-Tier Action Policy & ROI](docs/action_policy_and_roi.md)
* [AI-Assisted Engineering & Validation Log](docs/ai_validation_log.md)
* [Power BI Build Guide & DAX Library](dashboards/powerbi_build_guide.md)
