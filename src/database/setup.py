"""
Initialise a DuckDB in-process database from the processed SRAG parquet file.

The connection is module-level so tools can share it without re-opening.
"""

import logging
from pathlib import Path

import duckdb
import pandas as pd

from src.data.preprocessing import preprocess, save_processed

logger = logging.getLogger(__name__)

_conn: duckdb.DuckDBPyConnection | None = None
_TABLE = "srag"


def get_connection() -> duckdb.DuckDBPyConnection:
    global _conn
    if _conn is None:
        raise RuntimeError("Database not initialised. Call setup() first.")
    return _conn


def setup(csv_path: str | Path, processed_path: str | Path = "data/processed/srag.parquet") -> None:
    """
    Load the SRAG dataset into an in-memory DuckDB table.

    If the processed parquet already exists it is loaded directly,
    otherwise the raw CSV is preprocessed and the parquet is saved.
    """
    global _conn

    processed = Path(processed_path)

    if processed.exists():
        logger.info("Loading from cached parquet: %s", processed)
        df = pd.read_parquet(processed)
    else:
        logger.info("Preprocessing raw CSV (first run) …")
        df = preprocess(csv_path)
        save_processed(df, processed)

    _conn = duckdb.connect(database=":memory:")
    _conn.register(_TABLE, df)
    total = _conn.execute(f"SELECT COUNT(*) FROM {_TABLE}").fetchone()[0]
    logger.info("DuckDB ready. Table '%s' has %d rows.", _TABLE, total)


def query(sql: str) -> pd.DataFrame:
    """Run arbitrary SQL and return a DataFrame."""
    conn = get_connection()
    try:
        result = conn.execute(sql).fetchdf()
        return result
    except Exception as exc:
        logger.error("Query failed: %s\nSQL: %s", exc, sql)
        raise
