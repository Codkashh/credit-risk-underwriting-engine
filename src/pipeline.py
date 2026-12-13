"""Phase 12: End-to-End Pipeline Orchestrator with DuckDB Run Observability & Incremental Demo.

Usage:
    python src/pipeline.py                       # Core warehouse pipeline (ingest -> DQ -> SQL marts)
    python src/pipeline.py --with-ml             # Full pipeline including stats + LightGBM + Action Mart
    python src/pipeline.py --simulate-incremental # Demonstrate idempotent incremental batch loading
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.ingestion.load_raw import run_ingestion
from src.ingestion.run_transforms import run_transforms
from src.quality.validate_raw import run_quality_suite
from src.utils.config import get_duckdb_connection, load_config

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("pipeline")


def log_pipeline_run(step: str, status: str, duration_sec: float, run_id: str, notes: str = "") -> None:
    cfg = load_config()
    con = get_duckdb_connection(cfg, read_only=False)
    con.execute("CREATE SCHEMA IF NOT EXISTS raw;")
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS raw._pipeline_runs (
            run_id VARCHAR,
            step VARCHAR,
            status VARCHAR,
            duration_sec DOUBLE,
            notes VARCHAR,
            logged_at TIMESTAMP
        );
        """
    )
    con.execute(
        "INSERT INTO raw._pipeline_runs VALUES (?, ?, ?, ?, ?, ?);",
        [run_id, step, status, round(duration_sec, 2), notes, datetime.now(UTC)],
    )
    con.close()


def simulate_incremental_batches() -> None:
    """Demonstrate idempotent incremental upsert into a partitioned application intake table."""
    cfg = load_config()
    con = get_duckdb_connection(cfg, read_only=False)
    con.execute("CREATE SCHEMA IF NOT EXISTS ops;")
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS ops.incremental_applications (
            sk_id_curr BIGINT PRIMARY KEY,
            batch_id INTEGER,
            amt_credit DOUBLE,
            target INTEGER,
            ingested_at TIMESTAMP
        );
        """
    )
    # Simulate 3 idempotent batches of 10,000 rows each using INSERT OR REPLACE (upsert)
    for batch_id in (1, 2, 3):
        offset = (batch_id - 1) * 10_000
        con.execute(
            f"""
            INSERT OR REPLACE INTO ops.incremental_applications
            SELECT
                sk_id_curr,
                {batch_id} AS batch_id,
                amt_credit,
                target,
                CURRENT_TIMESTAMP AS ingested_at
            FROM marts.fct_loan_applications
            ORDER BY sk_id_curr
            LIMIT 10000 OFFSET {offset};
            """
        )
    # Re-run batch 2 to prove zero duplication on retry
    con.execute(
        """
        INSERT OR REPLACE INTO ops.incremental_applications
        SELECT sk_id_curr, 2, amt_credit, target, CURRENT_TIMESTAMP
        FROM marts.fct_loan_applications
        ORDER BY sk_id_curr
        LIMIT 10000 OFFSET 10000;
        """
    )
    total, distinct_pk = con.execute(
        "SELECT COUNT(*), COUNT(DISTINCT sk_id_curr) FROM ops.incremental_applications;"
    ).fetchone()
    con.close()
    assert total == 30_000 and distinct_pk == 30_000, f"Idempotency failed: {total} vs {distinct_pk}"
    logger.info("Incremental upsert demo PASSED: 3 batches + 1 retry -> exact %s unique rows", f"{total:,}")


def run_pipeline(with_ml: bool = False, simulate_inc: bool = False) -> None:
    run_id = str(uuid.uuid4())[:8]
    logger.info("=== Pipeline run_id=%s started ===", run_id)

    steps = [
        ("01_raw_ingestion", lambda: run_ingestion(force=False)),
        ("02_raw_quality_gate", _run_dq_gate),
        ("03_sql_transforms", run_transforms),
    ]
    if with_ml:
        from src.ml.statistical_validation import run_statistical_validation
        from src.ml.train_pd_model import run_training_and_policy

        steps.append(("04_statistical_validation", run_statistical_validation))
        steps.append(("05_pd_model_and_action_mart", run_training_and_policy))

    if simulate_inc:
        steps.append(("06_incremental_upsert_demo", simulate_incremental_batches))

    for name, fn in steps:
        t0 = time.perf_counter()
        try:
            fn()
            dur = time.perf_counter() - t0
            log_pipeline_run(name, "SUCCESS", dur, run_id)
            logger.info("STEP %s -> SUCCESS (%.2fs)", name, dur)
        except Exception as exc:
            dur = time.perf_counter() - t0
            log_pipeline_run(name, "FAILED", dur, run_id, str(exc)[:200])
            logger.exception("STEP %s -> FAILED", name)
            raise

    logger.info("=== Pipeline run_id=%s completed cleanly ===", run_id)


def _run_dq_gate() -> None:
    results = run_quality_suite()
    fails = [r for r in results if r.status == "FAIL"]
    if fails:
        raise RuntimeError(f"Hard DQ failures: {[r.check_id for r in fails]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="End-to-End Credit Risk Warehouse & ML Pipeline.")
    parser.add_argument("--with-ml", action="store_true", help="Include statistical validation & ML training.")
    parser.add_argument("--simulate-incremental", action="store_true", help="Run idempotent incremental upsert demo.")
    args = parser.parse_args()
    run_pipeline(with_ml=args.with_ml, simulate_inc=args.simulate_incremental)
