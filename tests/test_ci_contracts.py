"""Fast, data-independent CI unit tests (run in GitHub Actions without 2.5 GB Kaggle files)."""

from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd
import pandera.errors
import pytest

from src.ml.train_pd_model import assign_risk_tier, compute_psi, ks_statistic
from src.quality.contracts import RAW_APPLICATION_TRAIN_CONTRACT


def _sample_valid_app_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "SK_ID_CURR": [100001, 100002, 100003],
            "TARGET": [0, 1, 0],
            "NAME_CONTRACT_TYPE": ["Cash loans", "Revolving loans", "Cash loans"],
            "AMT_INCOME_TOTAL": [150000.0, 90000.0, 220000.0],
            "AMT_CREDIT": [450000.0, 250000.0, 600000.0],
            "AMT_ANNUITY": [24000.0, 15000.0, np.nan],
            "DAYS_BIRTH": [-12000, -9500, -18000],
            "EXT_SOURCE_1": [0.55, np.nan, 0.81],
            "EXT_SOURCE_2": [0.62, 0.21, 0.74],
            "EXT_SOURCE_3": [np.nan, 0.18, 0.69],
        }
    )


def test_pandera_contract_accepts_valid_data() -> None:
    df = _sample_valid_app_df()
    validated = RAW_APPLICATION_TRAIN_CONTRACT.validate(df, lazy=True)
    assert len(validated) == 3


def test_pandera_contract_rejects_bad_target_and_negative_credit() -> None:
    df = _sample_valid_app_df()
    df.loc[0, "TARGET"] = 2
    df.loc[1, "AMT_CREDIT"] = -500.0
    with pytest.raises(pandera.errors.SchemaErrors):
        RAW_APPLICATION_TRAIN_CONTRACT.validate(df, lazy=True)


def test_scd2_island_and_gaps_sql_logic_in_memory() -> None:
    con = duckdb.connect(":memory:")
    con.execute(
        """
        CREATE TABLE pos_sample (sk_id_prev INT, sk_id_curr INT, months_balance INT, contract_status VARCHAR);
        INSERT INTO pos_sample VALUES
            (1, 100, -5, 'Active'),
            (1, 100, -4, 'Active'),
            (1, 100, -3, 'Demand'),
            (1, 100, -2, 'Active'),
            (1, 100, -1, 'Completed');
        """
    )
    rows = con.execute(
        """
        WITH ordered AS (
            SELECT *, LAG(contract_status) OVER (PARTITION BY sk_id_prev ORDER BY months_balance) AS prev_s
            FROM pos_sample
        ),
        islands AS (
            SELECT *,
                   SUM(CASE WHEN prev_s IS NULL OR contract_status <> prev_s THEN 1 ELSE 0 END)
                   OVER (PARTITION BY sk_id_prev ORDER BY months_balance) AS grp
            FROM ordered
        )
        SELECT contract_status, MIN(months_balance), MAX(months_balance),
               (grp = MAX(grp) OVER (PARTITION BY sk_id_prev)) AS is_current
        FROM islands
        GROUP BY sk_id_prev, contract_status, grp
        ORDER BY MIN(months_balance);
        """
    ).fetchall()
    con.close()
    assert rows == [
        ("Active", -5, -4, False),
        ("Demand", -3, -3, False),
        ("Active", -2, -2, False),
        ("Completed", -1, -1, True),
    ]


def test_ml_metrics_psi_and_risk_tiers() -> None:
    y = np.array([0, 0, 0, 1, 1])
    p = np.array([0.02, 0.06, 0.12, 0.20, 0.35])
    assert ks_statistic(y, p) == pytest.approx(1.0)
    assert compute_psi(p, p, bins=5) < 0.01

    tiers, actions = assign_risk_tier(p)
    assert tiers[0] == "1. Prime (<4%)"
    assert actions[2] == "Manual Underwriting Queue"
    assert actions[4] == "Auto-Decline (+ SHAP Reason Codes)"
