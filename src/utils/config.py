"""Central configuration loader and memory-safe DuckDB connection helper."""

from pathlib import Path
from typing import Any

import duckdb
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "settings.yaml"


def load_config(config_path: Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    """Load YAML configuration and resolve project-relative paths."""
    with config_path.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    resolved_paths: dict[str, Path] = {}
    for key, rel_path in cfg["paths"].items():
        full_path = PROJECT_ROOT / rel_path
        resolved_paths[key] = full_path
    cfg["resolved_paths"] = resolved_paths
    return cfg


def get_duckdb_connection(
    cfg: dict[str, Any] | None = None,
    read_only: bool = False,
) -> duckdb.DuckDBPyConnection:
    """Return a DuckDB connection configured for safe execution on 8 GB RAM."""
    if cfg is None:
        cfg = load_config()

    paths = cfg["resolved_paths"]
    paths["temp_dir"].mkdir(parents=True, exist_ok=True)
    paths["duckdb_path"].parent.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(paths["duckdb_path"]), read_only=read_only)
    db_cfg = cfg["duckdb"]

    con.execute(f"SET memory_limit = '{db_cfg['memory_limit']}';")
    con.execute(f"SET threads = {int(db_cfg['threads'])};")
    con.execute(f"SET temp_directory = '{paths['temp_dir'].as_posix()}';")
    if not db_cfg.get("preserve_insertion_order", False):
        con.execute("SET preserve_insertion_order = false;")

    return con
