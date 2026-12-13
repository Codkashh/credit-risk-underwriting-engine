"""Automated pytest suite verifying Phase 5 Star Schema grain, sentinel cleanup, and SCD Type 2 integrity."""

from src.utils.config import get_duckdb_connection, load_config


def _con():
    return get_duckdb_connection(load_config(), read_only=True)


def test_fct_loan_applications_exact_grain_no_fanout() -> None:
    con = _con()
    try:
        total, distinct_id = con.execute(
            "SELECT COUNT(*), COUNT(DISTINCT sk_id_curr) FROM marts.fct_loan_applications;"
        ).fetchone()
        assert total == 307_511, f"Expected 307,511 rows, got {total}"
        assert distinct_id == 307_511, f"Fan-out detected! Distinct IDs={distinct_id}"
    finally:
        con.close()


def test_fct_loan_applications_test_exact_grain() -> None:
    con = _con()
    try:
        total, distinct_id = con.execute(
            "SELECT COUNT(*), COUNT(DISTINCT sk_id_curr) FROM marts.fct_loan_applications_test;"
        ).fetchone()
        assert total == 48_744
        assert distinct_id == 48_744
    finally:
        con.close()


def test_days_employed_sentinel_eliminated_in_marts() -> None:
    con = _con()
    try:
        bad_rows = con.execute(
            "SELECT COUNT(*) FROM marts.dim_applicant_profile WHERE employment_years > 100;"
        ).fetchone()[0]
        flagged_rows = con.execute(
            "SELECT COUNT(*) FROM marts.dim_applicant_profile WHERE is_days_employed_anomaly = TRUE;"
        ).fetchone()[0]
        assert bad_rows == 0, f"Found {bad_rows} uncleaned employment_years > 100"
        assert flagged_rows == 55_374, f"Expected 55,374 sentinel flags, got {flagged_rows}"
    finally:
        con.close()


def test_scd2_single_current_row_and_no_overlapping_windows() -> None:
    con = _con()
    try:
        # 1. Every sk_id_prev must have exactly 1 is_current = TRUE row
        bad_current = con.execute(
            """
            SELECT COUNT(*) FROM (
                SELECT sk_id_prev, SUM(CASE WHEN is_current THEN 1 ELSE 0 END) AS cur_cnt
                FROM marts.dim_credit_account_status_scd2
                GROUP BY sk_id_prev
                HAVING cur_cnt <> 1
            );
            """
        ).fetchone()[0]
        assert bad_current == 0, f"Found {bad_current} contracts without exactly 1 current SCD2 row"

        # 2. Zero overlapping [valid_from_month, valid_to_month] ranges per sk_id_prev
        overlaps = con.execute(
            """
            WITH ordered AS (
                SELECT
                    sk_id_prev,
                    valid_from_month,
                    valid_to_month,
                    LAG(valid_to_month) OVER (PARTITION BY sk_id_prev ORDER BY valid_from_month) AS prev_to
                FROM marts.dim_credit_account_status_scd2
            )
            SELECT COUNT(*) FROM ordered WHERE prev_to IS NOT NULL AND valid_from_month <= prev_to;
            """
        ).fetchone()[0]
        assert overlaps == 0, f"Found {overlaps} overlapping SCD2 intervals"
    finally:
        con.close()
