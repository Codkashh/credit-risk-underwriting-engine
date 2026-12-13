# Phase 6: SQL Query Optimization Benchmark (`EXPLAIN ANALYZE`)

Tested on **13.6M rows** (`raw.installments_payments`) joined to **307,511 rows** (`raw.application_train`) in DuckDB (4 GB RAM cap, 3 runs each after cache warm-up).

## Before vs. After Results

| Version | Pattern | Run 1 (s) | Run 2 (s) | Run 3 (s) | Median (s) | Correctness |
|---|---|---:|---:|---:|---:|---|
| **Before (Naive)** | Join 13.6M rows first, `SELECT *`, `COUNT(DISTINCT)` after fan-out | 0.928 | 0.780 | 0.832 | **0.832s** | Biased `AVG(TARGET)` due to 1:N row explosion! |
| **After (Optimized)** | Predicate pushdown (`DAYS_INSTALMENT >= -365`), column pruning, pre-aggregate CTE to `SK_ID_CURR` grain before join | 0.505 | 0.478 | 0.544 | **0.505s** | 100% exact applicant-level grain |

**Measured Speedup:** **`1.65x` faster (`39.3%` latency reduction)** — *and* eliminates silent 1:N average-weighting bias.

## Why the Optimized Query Wins
1. **Column Pruning on Parquet:** Reading only 3 columns (`SK_ID_CURR`, `DAYS_INSTALMENT`, `DAYS_ENTRY_PAYMENT`) instead of all 122 + 8 columns cuts disk I/O dramatically.
2. **Predicate Pushdown + Early Aggregation:** Filtering `DAYS_INSTALMENT >= -365` and collapsing 13.6M rows down to ~230K unique `SK_ID_CURR` rows *before* the hash join shrinks the join build side by >50x.
3. **Eliminates `COUNT(DISTINCT)` + Grain Bias:** Because the CTE is guaranteed 1 row per `SK_ID_CURR`, `AVG(TARGET)` is mathematically exact and `COUNT(*)` replaces expensive `COUNT(DISTINCT)`.

## Optimized `EXPLAIN ANALYZE` Plan Excerpt
```text
╭─ Summary ──────────╮
│ Total Time: 0.550s │
│ Data Read: 83.8 MB │
╰────────────────────╯
╭─ Order By ──────────────────────────────────────────────────────────────────────────────────────╮
│ Order By: apps DESC                                                                             │
│ 7 rows                                                                                      0µs │
╰────────────────────────────────────────────────┬────────────────────────────────────────────────╯
╭─ Projection ───────────────────────────────────┴────────────────────────────────────────────────╮
│ Projections: NAME_INCOME_TYPE, apps, true_applicant_default_pct, avg_applicant_late_pct         │
│ 7 rows                                                                                      0µs │
╰────────────────────────────────────────────────┬────────────────────────────────────────────────╯
╭─ Hash Group By ────────────────────────────────┴────────────────────────────────────────────────╮
│ Groups: #0                                                                                      │
│ Aggregates: count_star(), avg(#1), avg(#2)                                                      │
│ 7 rows                                                                                   10.0ms │
╰────────────────────────────────────────────────┬────────────────────────────────────────────────╯
╭─ Projection ───────────────────────────────────┴────────────────────────────────────────────────╮
│ Projections: NAME_INCOME_TYPE, TARGET, late_rate_12m                                            │
│ 217,478 rows                                                                                0µs │
╰────────────────────────────────────────────────┬────────────────────────────────────────────────╯
╭─ Hash Join ────────────────────────────────────┴────────────────────────────────────────────────╮
│ Join Type: INNER                                                                                │
│ Conditions: SK_ID_CURR = SK_ID_CURR                                                             │
│ 217,478 rows                                                                             10.0ms │
╰────────────────────────────────────────────────┬────────────────────────────────────────────────╯
                                                 ├──────────────────────────────────────────────────────────────────────────────────────────────────────╮
╭─ Table Scan ───────────────────────────────────┴────
```
