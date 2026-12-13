"""Phase 5: Execute layered SQL transformations (Staging -> Intermediate -> Marts) & export BI Parquet."""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.utils.config import get_duckdb_connection, load_config

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("transforms")

SQL_FILES = [
    PROJECT_ROOT / "sql" / "staging" / "01_staging.sql",
    PROJECT_ROOT / "sql" / "intermediate" / "02_intermediate.sql",
    PROJECT_ROOT / "sql" / "marts" / "03_marts.sql",
]

EXPORT_MARTS = [
    "dim_contract_type",
    "dim_applicant_profile",
    "dim_credit_account_status_scd2",
    "fct_loan_applications",
    "fct_loan_applications_test",
    "fct_installment_vintage_monthly",
]


def run_transforms() -> None:
    cfg = load_config()
    marts_dir: Path = cfg["resolved_paths"]["marts_dir"]
    marts_dir.mkdir(parents=True, exist_ok=True)

    con = get_duckdb_connection(cfg)
    t_all = time.perf_counter()

    for sql_file in SQL_FILES:
        t0 = time.perf_counter()
        logger.info("Executing %s ...", sql_file.relative_to(PROJECT_ROOT))
        sql_text = sql_file.read_text(encoding="utf-8")
        con.execute(sql_text)
        logger.info("Completed %s in %.2fs", sql_file.name, time.perf_counter() - t0)

    logger.info("Exporting marts to Parquet for Power BI & ML...")
    for table in EXPORT_MARTS:
        out_path = marts_dir / f"{table}.parquet"
        con.execute(
            f"COPY marts.{table} TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD);"
        )
        rows = con.execute(f"SELECT COUNT(*) FROM marts.{table};").fetchone()[0]
        size_mb = out_path.stat().st_size / (1024 * 1024)
        logger.info("EXPORTED | marts.%-32s | rows=%10s | %.2f MB", table, f"{rows:,}", size_mb)

    con.close()
    logger.info("All Phase 5 transformations completed in %.2fs", time.perf_counter() - t_all)


if __name__ == "__main__":
    run_transforms()
