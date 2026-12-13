"""Phase 3: Idempotent, memory-safe raw ingestion (CSV -> ZSTD Parquet -> DuckDB raw views).

Engineered for 8 GB RAM / 50 GB SSD constraints:
- Streams CSV directly to ZSTD-compressed Parquet via DuckDB (never loads raw CSVs into pandas)
- Tracks SHA-256 checksums in `raw._ingestion_log` so re-runs are 100% idempotent
- Registers DuckDB views over Parquet to avoid duplicating gigabytes on disk
- Auto-generates `docs/raw_schema_quirks.md` from live warehouse profiling
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.utils.config import get_duckdb_connection, load_config


def setup_logger(logs_dir: Path) -> logging.Logger:
    logs_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("raw_ingestion")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
        fh = logging.FileHandler(logs_dir / "ingestion.log", encoding="utf-8")
        fh.setFormatter(fmt)
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        logger.addHandler(fh)
        logger.addHandler(sh)
    return logger


def sha256_file(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    """Compute SHA-256 checksum in 8 MB chunks to keep RAM flat."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def ensure_metadata_table(con) -> None:
    con.execute("CREATE SCHEMA IF NOT EXISTS raw;")
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS raw._ingestion_log (
            run_id VARCHAR,
            table_name VARCHAR,
            source_file VARCHAR,
            file_sha256 VARCHAR,
            row_count BIGINT,
            col_count INTEGER,
            csv_size_mb DOUBLE,
            parquet_size_mb DOUBLE,
            compression_ratio DOUBLE,
            duration_sec DOUBLE,
            status VARCHAR,
            loaded_at TIMESTAMP
        );
        """
    )


def get_last_loaded_checksum(con, table_name: str) -> str | None:
    res = con.execute(
        """
        SELECT file_sha256
        FROM raw._ingestion_log
        WHERE table_name = ? AND status = 'LOADED'
        ORDER BY loaded_at DESC
        LIMIT 1;
        """,
        [table_name],
    ).fetchone()
    return res[0] if res else None


def generate_quirks_doc(con, output_path: Path) -> None:
    """Profile raw tables in DuckDB and write docs/raw_schema_quirks.md."""
    summary_rows = con.execute(
        """
        WITH latest AS (
            SELECT *,
                   ROW_NUMBER() OVER (PARTITION BY table_name ORDER BY loaded_at DESC) AS rn
            FROM raw._ingestion_log
            WHERE status IN ('LOADED', 'SKIPPED_UNCHANGED')
        )
        SELECT table_name, row_count, col_count, csv_size_mb, parquet_size_mb, compression_ratio
        FROM latest
        WHERE rn = 1
        ORDER BY row_count DESC;
        """
    ).fetchall()

    # Targeted Home Credit quirk checks
    app_quirks = con.execute(
        """
        SELECT
            COUNT(*) AS total_rows,
            SUM(CASE WHEN TARGET = 1 THEN 1 ELSE 0 END) AS default_rows,
            ROUND(100.0 * AVG(TARGET), 2) AS default_rate_pct,
            SUM(CASE WHEN DAYS_EMPLOYED = 365243 THEN 1 ELSE 0 END) AS days_employed_sentinel_rows,
            ROUND(100.0 * AVG(CASE WHEN DAYS_EMPLOYED = 365243 THEN 1.0 ELSE 0.0 END), 2) AS sentinel_pct,
            SUM(CASE WHEN CODE_GENDER = 'XNA' THEN 1 ELSE 0 END) AS gender_xna_rows,
            SUM(CASE WHEN ORGANIZATION_TYPE = 'XNA' THEN 1 ELSE 0 END) AS org_xna_rows,
            SUM(CASE WHEN AMT_ANNUITY IS NULL THEN 1 ELSE 0 END) AS null_annuity_rows,
            SUM(CASE WHEN EXT_SOURCE_1 IS NULL THEN 1 ELSE 0 END) AS null_ext1_rows,
            SUM(CASE WHEN EXT_SOURCE_2 IS NULL THEN 1 ELSE 0 END) AS null_ext2_rows,
            SUM(CASE WHEN EXT_SOURCE_3 IS NULL THEN 1 ELSE 0 END) AS null_ext3_rows
        FROM raw.application_train;
        """
    ).fetchone()

    inst_quirks = con.execute(
        """
        SELECT
            COUNT(*) AS total_rows,
            SUM(CASE WHEN DAYS_ENTRY_PAYMENT IS NULL THEN 1 ELSE 0 END) AS null_payment_day_rows,
            SUM(CASE WHEN AMT_PAYMENT IS NULL THEN 1 ELSE 0 END) AS null_amt_payment_rows,
            SUM(CASE WHEN DAYS_ENTRY_PAYMENT > DAYS_INSTALMENT THEN 1 ELSE 0 END) AS late_payment_rows,
            ROUND(100.0 * AVG(CASE WHEN DAYS_ENTRY_PAYMENT > DAYS_INSTALMENT THEN 1.0 ELSE 0.0 END), 2) AS late_pct
        FROM raw.installments_payments;
        """
    ).fetchone()

    total_rows = sum(r[1] for r in summary_rows)
    total_csv = sum(r[3] for r in summary_rows)
    total_pq = sum(r[4] for r in summary_rows)

    lines = [
        "# Phase 3: Raw Layer Schema & Data Quirks Report",
        "",
        "Auto-generated from live DuckDB profiling after idempotent CSV → ZSTD Parquet ingestion.",
        "",
        "## 1. Raw Warehouse Inventory & Compression Summary",
        "",
        "| Table Name | Rows | Columns | Raw CSV (MB) | ZSTD Parquet (MB) | Compression |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for t, rows, cols, csv_mb, pq_mb, ratio in summary_rows:
        lines.append(
            f"| `raw.{t}` | {rows:,} | {cols} | {csv_mb:,.2f} | {pq_mb:,.2f} | {ratio:.2f}x |"
        )
    lines.append(
        f"| **TOTAL** | **{total_rows:,}** | — | **{total_csv:,.2f}** | **{total_pq:,.2f}** | **{total_csv / max(total_pq, 0.01):.2f}x** |"
    )

    lines.extend(
        [
            "",
            "## 2. Verified Data Quality Quirks & Staging Decisions",
            "",
            "### `raw.application_train`",
            f"- **Target Class Imbalance:** `{app_quirks[1]:,}` defaults out of `{app_quirks[0]:,}` applications (**{app_quirks[2]}%** default rate) → Accuracy is invalid; evaluate using PR-AUC, KS-Statistic, Brier Score, and ECL.",
            f"- **`DAYS_EMPLOYED = 365243` Sentinel:** `{app_quirks[3]:,}` rows (**{app_quirks[4]}%**) carry the `+365,243` (~1,000 years) placeholder, matching `{app_quirks[6]:,}` rows with `ORGANIZATION_TYPE = 'XNA'` → Replace with `NULL` in staging and add `is_days_employed_anomaly` flag.",
            f"- **Gender `'XNA'`:** `{app_quirks[5]:,}` rows → Standardize to `NULL` / `'Unknown'` in staging.",
            f"- **Missing `AMT_ANNUITY`:** `{app_quirks[7]:,}` rows → Handle safely with `NULLIF` in affordability ratios.",
            f"- **External Bureau Scores Missingness (MNAR Signal):** `EXT_SOURCE_1` null = `{app_quirks[8]:,}`, `EXT_SOURCE_2` null = `{app_quirks[9]:,}`, `EXT_SOURCE_3` null = `{app_quirks[10]:,}` → **Do NOT drop**; missingness indicates thin-file / new-to-credit borrowers.",
            "",
            "### `raw.installments_payments`",
            f"- **Scale:** `{inst_quirks[0]:,}` historical repayment rows (one-to-many with `SK_ID_CURR` — must pre-aggregate before joining to prevent row explosion).",
            f"- **Missing Payment Dates/Amounts:** `DAYS_ENTRY_PAYMENT` null = `{inst_quirks[1]:,}`, `AMT_PAYMENT` null = `{inst_quirks[2]:,}`.",
            f"- **Sign Convention Check:** Both `DAYS_ENTRY_PAYMENT` and `DAYS_INSTALMENT` are negative offsets relative to current application date. `{inst_quirks[3]:,}` rows (**{inst_quirks[4]}%**) have `DAYS_ENTRY_PAYMENT > DAYS_INSTALMENT`, representing late installment payments.",
            "",
            "### Relational Grain Warning",
            "- All 6 historical tables (`bureau`, `bureau_balance`, `previous_application`, `POS_CASH_balance`, `credit_card_balance`, `installments_payments`) have **one-to-many** relationships with `SK_ID_CURR`. Joining any of them directly to `application_train` without pre-aggregation causes severe row fan-out.",
        ]
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_ingestion(force: bool = False) -> None:
    cfg = load_config()
    paths = cfg["resolved_paths"]
    logger = setup_logger(paths["logs_dir"])

    raw_dir: Path = paths["raw_dir"]
    parquet_dir: Path = paths["parquet_dir"]
    parquet_dir.mkdir(parents=True, exist_ok=True)

    run_id = str(uuid.uuid4())[:8]
    logger.info("Starting raw ingestion run_id=%s (force=%s)", run_id, force)

    con = get_duckdb_connection(cfg)
    ensure_metadata_table(con)

    tables: list[str] = cfg["raw_tables"]
    for table in tables:
        csv_path = raw_dir / f"{table}.csv"
        pq_path = parquet_dir / f"{table}.parquet"

        if not csv_path.exists():
            logger.error("Missing expected raw CSV: %s", csv_path)
            raise FileNotFoundError(f"Missing raw CSV: {csv_path}")

        t0 = time.perf_counter()
        checksum = sha256_file(csv_path)
        prev_checksum = get_last_loaded_checksum(con, table)
        csv_mb = csv_path.stat().st_size / (1024 * 1024)

        if not force and prev_checksum == checksum and pq_path.exists():
            # Ensure view still points to Parquet and log idempotent skip
            con.execute(
                f"CREATE OR REPLACE VIEW raw.{table} AS SELECT * FROM read_parquet('{pq_path.as_posix()}');"
            )
            row_count = con.execute(f"SELECT COUNT(*) FROM raw.{table};").fetchone()[0]
            col_count = len(con.execute(f"DESCRIBE raw.{table};").fetchall())
            pq_mb = pq_path.stat().st_size / (1024 * 1024)
            dur = time.perf_counter() - t0
            con.execute(
                """
                INSERT INTO raw._ingestion_log VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                [
                    run_id,
                    table,
                    csv_path.name,
                    checksum,
                    row_count,
                    col_count,
                    round(csv_mb, 2),
                    round(pq_mb, 2),
                    round(csv_mb / max(pq_mb, 0.01), 2),
                    round(dur, 2),
                    "SKIPPED_UNCHANGED",
                    datetime.now(UTC),
                ],
            )
            logger.info("SKIPPED_UNCHANGED | raw.%s | rows=%s | %.2fs", table, f"{row_count:,}", dur)
            continue

        # Stream CSV directly into ZSTD-compressed Parquet using DuckDB out-of-core engine
        con.execute(
            f"""
            COPY (
                SELECT * FROM read_csv_auto(
                    '{csv_path.as_posix()}',
                    header=true,
                    sample_size=200000,
                    ignore_errors=false
                )
            )
            TO '{pq_path.as_posix()}'
            (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 100000);
            """
        )

        con.execute(
            f"CREATE OR REPLACE VIEW raw.{table} AS SELECT * FROM read_parquet('{pq_path.as_posix()}');"
        )

        row_count = con.execute(f"SELECT COUNT(*) FROM raw.{table};").fetchone()[0]
        col_count = len(con.execute(f"DESCRIBE raw.{table};").fetchall())
        pq_mb = pq_path.stat().st_size / (1024 * 1024)
        ratio = csv_mb / max(pq_mb, 0.01)
        dur = time.perf_counter() - t0

        con.execute(
            """
            INSERT INTO raw._ingestion_log VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            [
                run_id,
                table,
                csv_path.name,
                checksum,
                row_count,
                col_count,
                round(csv_mb, 2),
                round(pq_mb, 2),
                round(ratio, 2),
                round(dur, 2),
                "LOADED",
                datetime.now(UTC),
            ],
        )
        logger.info(
            "LOADED | raw.%s | rows=%s | cols=%d | %.1f MB -> %.1f MB (%.2fx) | %.2fs",
            table,
            f"{row_count:,}",
            col_count,
            csv_mb,
            pq_mb,
            ratio,
            dur,
        )

    quirks_path = PROJECT_ROOT / "docs" / "raw_schema_quirks.md"
    generate_quirks_doc(con, quirks_path)
    logger.info("Generated raw schema quirks report: %s", quirks_path)
    con.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Idempotent CSV -> Parquet -> DuckDB raw ingestion.")
    parser.add_argument("--force", action="store_true", help="Force reload even if checksum is unchanged.")
    args = parser.parse_args()
    run_ingestion(force=args.force)
