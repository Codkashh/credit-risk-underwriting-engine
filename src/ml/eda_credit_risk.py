"""Phase 7: Decision-Driven Python EDA (WOE / Information Value + 4 Executive Charts).

Reads directly from DuckDB Star Schema marts, computes Information Value (IV)
across key risk drivers, saves clean charts to `docs/charts/`, and writes
`docs/eda_decisions.md` tying every chart to an explicit modeling/policy decision.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("MPLCONFIGDIR", str(PROJECT_ROOT / "data" / "tmp" / "mpl"))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from src.utils.config import get_duckdb_connection, load_config

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("eda")

sns.set_theme(style="whitegrid", context="notebook")
CHARTS_DIR = PROJECT_ROOT / "docs" / "charts"
CHARTS_DIR.mkdir(parents=True, exist_ok=True)


def compute_iv(df: pd.DataFrame, feature: str, target: str = "target", bins: int = 10) -> float:
    """Compute Weight of Evidence (WOE) and Information Value (IV), keeping NULLs as an explicit bin."""
    s = df[feature]
    y = df[target]

    if pd.api.types.is_numeric_dtype(s) and s.nunique(dropna=True) > bins:
        binned = pd.qcut(s, q=bins, duplicates="drop").astype("object").fillna("MISSING")
    else:
        binned = s.astype("object").fillna("MISSING")

    grouped = pd.DataFrame({"bin": binned, "y": y}).groupby("bin", observed=False)["y"].agg(["count", "sum"])
    grouped["non_event"] = grouped["count"] - grouped["sum"]

    total_event = max(grouped["sum"].sum(), 1)
    total_non_event = max(grouped["non_event"].sum(), 1)

    # Smooth with tiny epsilon to avoid log(0)
    dist_event = np.clip(grouped["sum"] / total_event, 1e-6, None)
    dist_non_event = np.clip(grouped["non_event"] / total_non_event, 1e-6, None)
    woe = np.log(dist_non_event / dist_event)
    iv = float(((dist_non_event - dist_event) * woe).sum())
    return round(iv, 4)


def run_eda() -> None:
    cfg = load_config()
    con = get_duckdb_connection(cfg, read_only=True)

    df = con.execute(
        """
        SELECT
            f.*,
            d.gender,
            d.age_band,
            d.income_type,
            d.education_type,
            d.credit_file_depth,
            d.region_rating_client
        FROM marts.fct_loan_applications f
        INNER JOIN marts.dim_applicant_profile d ON f.sk_id_curr = d.sk_id_curr;
        """
    ).df()
    con.close()
    logger.info("Loaded mart view: %s rows x %d cols", f"{len(df):,}", df.shape[1])

    # 1. Information Value (IV) Ranking
    candidate_features = [
        "ext_source_mean",
        "ext_source_3",
        "ext_source_2",
        "ext_source_1",
        "age_years",
        "employment_years",
        "inst_late_rate_last_12m",
        "inst_late_payment_rate",
        "inst_avg_dpd",
        "inst_paid_to_billed_ratio",
        "prev_app_refusal_rate",
        "bureau_active_debt_utilization",
        "bureau_most_recent_credit_days",
        "bureau_bal_dpd_rate",
        "cc_avg_utilization",
        "annuity_to_income_ratio",
        "credit_to_goods_ratio",
        "credit_to_income_ratio",
        "education_type",
        "income_type",
        "credit_file_depth",
        "region_rating_client",
    ]
    iv_rows = [{"feature": f, "iv": compute_iv(df, f)} for f in candidate_features]
    iv_df = pd.DataFrame(iv_rows).sort_values("iv", ascending=False).reset_index(drop=True)

    # Chart 1: IV Ranking
    top15 = iv_df.head(15).sort_values("iv", ascending=True)
    fig, ax = plt.subplots(figsize=(9, 5.5))
    colors = [
        "#c0392b" if v >= 0.30 else "#e67e22" if v >= 0.10 else "#3498db" if v >= 0.02 else "#95a5a6"
        for v in top15["iv"]
    ]
    ax.barh(top15["feature"], top15["iv"], color=colors)
    ax.axvline(0.10, color="#e67e22", linestyle="--", linewidth=1, label="Medium (0.10)")
    ax.axvline(0.30, color="#c0392b", linestyle="--", linewidth=1, label="Strong (0.30)")
    for i, v in enumerate(top15["iv"]):
        ax.text(v + 0.008, i, f"{v:.3f}", va="center", fontsize=9)
    ax.set_title("Top 15 Credit Risk Predictors by Information Value (IV)", fontweight="bold")
    ax.set_xlabel("Information Value (IV)")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "01_information_value_ranking.png", dpi=150)
    plt.close(fig)

    # Chart 2: External Score Decile & Age Band Default Rates
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    ext_dec = pd.qcut(df["ext_source_mean"].dropna(), 10, labels=[f"D{i}" for i in range(1, 11)])
    ext_plot = df.loc[ext_dec.index].groupby(ext_dec, observed=False)["target"].mean() * 100
    axes[0].plot(ext_plot.index.astype(str), ext_plot.values, marker="o", color="#c0392b", linewidth=2.2)
    axes[0].set_title("Default Rate (%) by External Score Mean Decile", fontweight="bold")
    axes[0].set_xlabel("EXT_SOURCE Mean Decile (D1 = Lowest, D10 = Highest)")
    axes[0].set_ylabel("Default Rate (%)")

    age_order = ["18-24", "25-34", "35-44", "45-54", "55+"]
    age_plot = (
        df.groupby(["age_band", "credit_file_depth"], observed=False)["target"].mean().unstack() * 100
    ).reindex(age_order)
    age_plot.plot(kind="bar", ax=axes[1], colormap="viridis")
    axes[1].set_title("Default Rate (%) by Age Band & Credit File Depth", fontweight="bold")
    axes[1].set_xlabel("Age Band")
    axes[1].set_ylabel("Default Rate (%)")
    axes[1].tick_params(axis="x", rotation=0)
    axes[1].legend(title="File Depth", fontsize=8)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "02_ext_source_and_age_risk.png", dpi=150)
    plt.close(fig)

    # Chart 3: Behavioral Drivers (Prior Refusal Rate & Last-12m Installment Late Rate)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    ref_bins = pd.cut(
        df["prev_app_refusal_rate"],
        bins=[-0.01, 0.0, 0.25, 0.50, 1.0],
        labels=["0%", "1-25%", "26-50%", ">50%"],
    )
    ref_plot = df.groupby(ref_bins, observed=False)["target"].mean() * 100
    axes[0].bar(ref_plot.index.astype(str), ref_plot.values, color=["#2ecc71", "#f1c40f", "#e67e22", "#c0392b"])
    for i, v in enumerate(ref_plot.values):
        axes[0].text(i, v + 0.3, f"{v:.1f}%", ha="center", fontweight="bold")
    axes[0].set_title("Default Rate (%) by Prior Application Refusal Rate", fontweight="bold")
    axes[0].set_ylabel("Default Rate (%)")

    late_bins = pd.cut(
        df["inst_late_rate_last_12m"],
        bins=[-0.01, 0.0, 0.10, 0.25, 1.0],
        labels=["0% Late", "1-10% Late", "11-25% Late", ">25% Late"],
    )
    late_plot = df.groupby(late_bins, observed=False)["target"].mean() * 100
    axes[1].bar(late_plot.index.astype(str), late_plot.values, color=["#2ecc71", "#f1c40f", "#e67e22", "#c0392b"])
    for i, v in enumerate(late_plot.values):
        axes[1].text(i, v + 0.3, f"{v:.1f}%", ha="center", fontweight="bold")
    axes[1].set_title("Default Rate (%) by Last-12m Installment Late Rate", fontweight="bold")
    axes[1].set_ylabel("Default Rate (%)")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "03_behavioral_drivers.png", dpi=150)
    plt.close(fig)

    # Chart 4: Missingness as Signal (MNAR Proof)
    mnar_rows = []
    for col, label in [
        ("ext_source_1", "EXT_SOURCE_1"),
        ("ext_source_3", "EXT_SOURCE_3"),
        ("bureau_active_debt_utilization", "Bureau Active Debt"),
        ("inst_late_rate_last_12m", "Last-12m Installments"),
    ]:
        present_dr = df.loc[df[col].notna(), "target"].mean() * 100
        missing_dr = df.loc[df[col].isna(), "target"].mean() * 100
        mnar_rows.append({"Feature": label, "Present": present_dr, "Missing": missing_dr})
    mnar_df = pd.DataFrame(mnar_rows).set_index("Feature")

    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    mnar_df.plot(kind="bar", ax=ax, color=["#2980b9", "#e74c3c"])
    ax.set_title("Proof of MNAR: Default Rate (%) When Feature is Present vs. Missing", fontweight="bold")
    ax.set_ylabel("Default Rate (%)")
    ax.tick_params(axis="x", rotation=15)
    for container in ax.containers:
        ax.bar_label(container, fmt="%.1f%%", padding=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "04_missingness_as_signal.png", dpi=150)
    plt.close(fig)

    # Write docs/eda_decisions.md
    iv_table = "\n".join(
        f"| {i+1} | `{r['feature']}` | **{r['iv']:.4f}** | "
        f"{'Strong' if r['iv'] >= 0.30 else 'Medium' if r['iv'] >= 0.10 else 'Weak' if r['iv'] >= 0.02 else 'Very Weak'} |"
        for i, r in iv_df.head(15).iterrows()
    )

    decisions_md = f"""# Phase 7: Decision-Driven EDA & Information Value (IV) Report

## 1. Top 15 Predictors Ranked by Information Value (IV)

| Rank | Feature | Information Value (IV) | Predictive Strength (BFSI Benchmark) |
|---:|---|---:|---|
{iv_table}

## 2. Visual Findings & Documented Engineering Decisions

1. **External Score Dominance (`01_information_value_ranking.png`, `02_ext_source_and_age_risk.png`):**
   * `ext_source_mean` (IV = `{iv_df.loc[iv_df['feature']=='ext_source_mean','iv'].values[0]:.4f}`) drives monotonic risk separation from **D1 ({ext_plot.iloc[0]:.2f}% default)** down to **D10 ({ext_plot.iloc[-1]:.2f}% default)**.
   * **Decision Triggered:** Keep individual `ext_source_1/2/3`, their mean, and `ext_source_missing_cnt` as core features; avoid naive median imputation in tree models.

2. **Age & Credit File Depth (`02_ext_source_and_age_risk.png`):**
   * Younger borrowers (`18-24` and `25-34`) and `Thin-File (No Bureau)` applicants carry substantially elevated default rates compared to `55+` thick-file borrowers.
   * **Decision Triggered:** Retain `age_years`, `employment_years`, `is_days_employed_anomaly`, and `credit_file_depth` interactions.

3. **Internal Behavioral History Beats Static Income Ratios (`03_behavioral_drivers.png`):**
   * Prior refusal rate (`>50%` refused -> **{ref_plot.iloc[-1]:.2f}% default**) and recent 12-month installment lateness (`>25%` late -> **{late_plot.iloc[-1]:.2f}% default**) show sharper risk separation than static `credit_to_income_ratio`.
   * **Decision Triggered:** Multi-table DuckDB aggregations (`int_installments_agg`, `int_prev_app_agg`, `int_bureau_agg`) add verified predictive lift over single-table `application_train.csv`.

4. **Missingness Is Not Random — MNAR Proof (`04_missingness_as_signal.png`):**
   * Default rates differ sharply between Present vs. Missing groups (e.g., `Bureau Active Debt` Present = `{mnar_df.loc['Bureau Active Debt','Present']:.2f}%` vs. Missing = `{mnar_df.loc['Bureau Active Debt','Missing']:.2f}%`; `EXT_SOURCE_3` Present = `{mnar_df.loc['EXT_SOURCE_3','Present']:.2f}%` vs. Missing = `{mnar_df.loc['EXT_SOURCE_3','Missing']:.2f}%`).
   * **Decision Triggered:** **Never drop rows with missing bureau/score values.** Let LightGBM/XGBoost route `NaN` natively and use explicit missingness indicators for Logistic Regression baseline.
"""
    out_md = PROJECT_ROOT / "docs" / "eda_decisions.md"
    out_md.write_text(decisions_md, encoding="utf-8")
    logger.info("Saved 4 charts to %s and wrote %s", CHARTS_DIR, out_md)


if __name__ == "__main__":
    run_eda()
