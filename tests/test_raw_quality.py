"""Automated pytest suite for Phase 4 raw layer data quality gates."""

from src.quality.validate_raw import run_quality_suite


def test_raw_layer_hard_quality_gates_pass() -> None:
    results = run_quality_suite()
    hard_failures = [r for r in results if r.status == "FAIL"]
    assert not hard_failures, f"Hard DQ failures: {[(r.check_id, r.notes) for r in hard_failures]}"
