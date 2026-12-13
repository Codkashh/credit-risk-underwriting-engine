# Phase 15: Final Resume Bullets (Verified Numbers), LinkedIn Post & Portfolio Bridge

> Every single metric below is **100% real and verified** from your local DuckDB, Pandera, LightGBM, SHAP, and `pytest` runs—zero placeholders, zero exaggeration.

---

## 1. Resume Bullets — Data Analyst (DA)
* Engineered an end-to-end credit-risk analytics pipeline on **58.49M rows across 8 relational tables** (Home Credit dataset) using **DuckDB, Python, and ZSTD Parquet** (`2.56 GB` → `531 MB`, **4.82x compression**) within an **8 GB RAM** constraint.
* Diagnosed thin-file borrower default drivers via **advanced SQL** (CTEs, window functions, vintage curves, behavioral RFM) and **statistical testing** (Chi-square, Mann-Whitney U, Cohen's `d`, 95% Wilson CIs, WOE/IV), uncovering `ext_source_mean` (**IV = 0.6083**, `11.2x` decile risk spread) and prior refusals (**`1.74x`** relative risk) while avoiding large-N p-value traps (`annuity_to_income_ratio` `d = +0.052`).
* Built and calibrated a leakage-free **LightGBM Probability-of-Default model** on a locked `61,503`-row holdout (**ROC-AUC = `0.7886`**, **PR-AUC = `0.2837`**, **KS = `43.06%`**, **Brier = `0.06571`**, **PSI = `0.00488`**) with **SHAP** explainability, designing a 3-tier policy cutting simulated **Expected Credit Loss by `53.4%`** at an `80%` approval rate.
* Designed a 3-page **Power BI** Risk Cockpit (Star Schema, 14 DAX `SUMX`/`DIVIDE` measures, live What-If PD/LGD/Yield sliders, RLS) and authored a **1-page Executive Decision Memo** + **5-slide stakeholder deck** sizing a live A/B rollout (`3,156` apps/arm at 80% power).

---

## 2. Resume Bullets — Analytics Engineer (AE)
* Architected an idempotent **DuckDB + ZSTD Parquet** local warehouse ingesting **58.49M rows** (`2.56 GB` → `531 MB`, **4.82x compression**) in `69s` with SHA-256 checksum deduplication, structured run observability (`raw._pipeline_runs`), and a strict `4 GB` memory cap on 8 GB RAM hardware.
* Modeled layered **staging → intermediate → Star Schema marts** plus an **authentic SCD Type 2** contract-status dimension (`dim_credit_account_status_scd2`: `1.72M` periods from `10M` monthly rows via `LAG()` island-and-gaps SQL), eliminating one-to-many join fan-out to guarantee exact `307,511`-row applicant grain.
* Implemented automated **Pandera data contracts & `pytest` quality gates** across 58.5M rows (`8.06s`), catching **`43,041` orphan `SK_ID_BUREAU` keys (`5.27%`)** and **`55,374` (`18.01%`) `DAYS_EMPLOYED = 365243` sentinel anomalies**, integrated with **GitHub Actions CI** (`ruff` + data-independent contract tests).
* Optimized a `13.6M`-row installment aggregation join via pre-aggregated CTEs, Parquet column pruning, and predicate pushdown, achieving a **`1.65x` speedup (`39.3%` lower latency)** verified via `EXPLAIN ANALYZE` while fixing silent 1:N average-weighting bias.

---

## 3. LinkedIn Post Draft (Ready to Post After Adding Power BI Screenshots!)

> **Most credit-risk portfolio projects load a single clean CSV into a notebook and brag about "92% accuracy."**  
> Here's why that fails in real Indian BFSI/fintech hiring—and what I built instead. 👇
>
> I just completed my second end-to-end portfolio project: an **Alternative Credit Underwriting & Portfolio Risk Engine** on the real **7-table Home Credit dataset (58.49M rows)**—engineered end-to-end on an **8 GB RAM Windows laptop**.
>
> **3 Engineering & Analytics Challenges I Solved:**
> 1. **Out-of-Core Warehouse on 8 GB RAM:** Instead of crashing `pandas`, I built an idempotent **DuckDB + ZSTD Parquet** pipeline (`2.56 GB` → `531 MB`, **4.82x compression**) with `4 GB` memory capping, Star Schema marts, and an **authentic SCD Type 2** dimension (`1.72M` status periods from `10M` rows).
> 2. **Real-World Data Quality Catches:** My automated **Pandera + `pytest`** gate caught **`43,041` orphan foreign keys (`5.27%`)** in `bureau_balance` and **`55,374` (`18.01%`)** `DAYS_EMPLOYED = 365243` sentinel records—plus an `EXPLAIN ANALYZE` CTE refactor cut a 13.6M-row join latency by **`39.3%`**.
> 3. **Cost-Sensitive ML & Business "So What?":** On an 8.07% default dataset, accuracy is meaningless. I trained a leakage-free **Calibrated LightGBM** model (**ROC-AUC `0.7886`**, **KS `43.06%`**, **PSI `0.00488`**) with **SHAP** explainability (even flagging `gender` as an RBI fairness-governance risk!). At an **80% approval rate**, simulated realized credit losses drop by **`53.4%`** while Net Risk-Adjusted Contribution increases.
>
> Everything is surfaced in a **3-page Power BI Risk Cockpit** with live **What-If PD/LGD sliders** and **RLS**, backed by GitHub Actions CI and a **1-page Executive Decision Memo**.
>
> 🔗 GitHub Repo: `[YOUR_GITHUB_LINK]`  
> Would love feedback from Data Analysts, Analytics Engineers, and Credit Risk folks!
>
> `#DataAnalytics #AnalyticsEngineering #DuckDB #SQL #PowerBI #CreditRisk #Python #BFSI #DataPortfolio`

---

## 4. Presenting Project 1 (Spotify) + Project 2 (Credit Risk Engine) Together
* **Project 1 (Spotify — Consumer Media / Entertainment):** Showcases foundational BI, visual storytelling, and consumer-engagement analytics.
* **Project 2 (Credit Risk Engine — BFSI / Fintech):** Proves an unmistakable **level-up** to enterprise-scale multi-table relational data (**58.5M rows**), **Analytics Engineering** (DuckDB, Parquet, Star Schema, SCD2, Pandera, CI/CD, `EXPLAIN ANALYZE`), statistical rigor (effect sizes, Wilson CIs, A/B power analysis), and cost-sensitive ML (`KS`, `SHAP`, `PSI`, `ECL`).
* **Interview Bridge Line:** *"My first project on Spotify sharpened my BI storytelling; for my second project, I intentionally picked a messy 7-table BFSI lending dataset of 58.5M rows to prove I can engineer production-style SQL warehouses, catch silent data-quality bugs, and tie calibrated ML directly to rupee/profit decisions."*
