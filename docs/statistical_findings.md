# Phase 8: Statistical Validation & Experimentation Report

> **Senior Rigor Note:** With `N = 307,511`, almost any trivial difference yields `p < 0.001`. Every test below therefore pairs `p-value` with **practical effect size** and **95% Wilson / Bootstrap Confidence Intervals**.

---

## 1. Thin-File vs. Thick-File Credit Depth (Chi-Square + 95% Wilson CIs)
* **Test:** $\chi^2 = 321.2$, `p = 1.80e-70`, **Cramér's V = `0.0323`** (small-to-modest standalone effect, meaningful at portfolio scale).

| Credit File Depth | Applications | Default Rate | 95% Wilson CI |
|---|---:|---:|---|
| Thin-File (No Bureau) | 44,020 | **10.12%** | [9.85%, 10.41%] |
| Light-File (1-2 Credits) | 71,707 | **8.20%** | [8.00%, 8.41%] |
| Thick-File (3+ Credits) | 191,784 | **7.55%** | [7.44%, 7.67%] |

* **Plain-English Takeaway:** Thin-file borrowers (no bureau record) default at **10.12%** vs. **7.55%** for thick-file borrowers (`+2.57` percentage points), with non-overlapping 95% CIs.

---

## 2. Prior Application Refusals (>25% vs. 0% Clean)
* **Test:** $\chi^2 = 1,500.7$, `p = 0.00e+00`, **Cramér's V = `0.0785`**, **Relative Risk = `1.74x`**.
* `>25% Refused`: **12.30%** default (95% CI: `[12.02%, 12.58%]`, `n = 52,897`)
* `0% Refused`: **7.07%** default (95% CI: `[6.96%, 7.19%]`, `n = 190,763`)
* **Plain-English Takeaway:** Applicants refused >25% of the time in prior applications are **`1.74x`** more likely to default.

---

## 3. Continuous Risk Drivers (Mann-Whitney U + Effect Sizes)

| Feature | Median (Repaid) | Median (Default) | Mann-Whitney p-value | Rank-Biserial `r` | Cohen's `d` | Practical Strength |
|---|---:|---:|---:|---:|---:|---|
| `ext_source_mean` | 0.534 | 0.399 | `0.00e+00` | `+0.433` | `-0.802` | **Large** |
| `inst_late_rate_last_12m` | 0.000 | 0.000 | `0.00e+00` | `-0.149` | `+0.270` | **Medium** |
| `employment_years` | 4.630 | 3.370 | `0.00e+00` | `+0.165` | `-0.293` | **Medium** |
| `annuity_to_income_ratio` | 0.162 | 0.169 | `1.60e-24` | `-0.039` | `+0.052` | **Negligible (Large-N trap!)** |

* **Plain-English Takeaway (Avoiding the Large-N Trap):** Notice `annuity_to_income_ratio` has a tiny `p-value` because `N=307K`, yet its **Cohen's d is negligible** — proving it should *not* be used as a standalone hard cutoff, whereas `ext_source_mean` has a **Large** practical effect size!

---

## 4. Small-Sample Confidence Check: SCD Type 2 `Demand` Lifecycle (`n = 312`)
* Observed Default Rate: **16.99%** | **95% Wilson CI: `[13.23%, 21.55%]`** vs. Portfolio Baseline **8.07%**.
* **Plain-English Takeaway:** Even with a small sample (`n = 312`), the entire 95% confidence interval (`13.23%` lower bound) sits well above the `8.07%` portfolio average — confirming that historical collection (`Demand`) status is a statistically reliable red flag.

---

## 5. Simulated Policy A/B Test (Bootstrap CI + Live Rollout Power Analysis)
Comparing **Policy A (Current Baseline: Approve All, DR = `8.07%`)** vs. **Policy B (Simple Risk Gate: `ext_source_mean >= 0.30` & `refusal_rate <= 50%`, Approval Rate = `87.32%`, DR = `6.26%`)**:

* **Bootstrap Loss Saved per 1,000 Approved Loans (LGD = 60%):** **`5,077,910`** currency units (95% Bootstrap CI: `[3,778,631, 6,300,565]`).
* **Live A/B Test Power Analysis (80% power, $\alpha = 0.05$):** To verify this `1.82` percentage-point default reduction in a live production champion/challenger test, the lender needs **`3,156` applications per arm** (`6,312` total).
* **Next Step (Phase 9):** Replace this simple 2-rule gate with a **calibrated LightGBM + SHAP PD model** to capture far more risk separation at an even higher approval rate.
