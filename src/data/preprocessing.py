"""
Load and preprocess the SRAG DATASUS dataset.

Applies column selection, type coercion, and filters out records
with critical fields absent or clearly erroneous.
"""

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

# Columns required for metric calculation
REQUIRED_COLS = [
    "DT_NOTIFIC",
    "DT_SIN_PRI",
    "EVOLUCAO",
    "UTI",
    "VACINA_COV",
    "CLASSI_FIN",
    "SG_UF_NOT",
]

# Columns we load (superset that may exist in the file)
CANDIDATE_COLS = REQUIRED_COLS + [
    "NU_NOTIFIC",
    "SEM_NOT",
    "DT_EVOLUCA",
    "DOSE_1_COV",
    "DOSE_2_COV",
    "DOSE_REF",
]

DATE_COLS = ["DT_NOTIFIC", "DT_SIN_PRI", "DT_EVOLUCA"]

# Sentinel value used by DATASUS for "ignored / unknown"
DATASUS_IGNORED = 9


def load_raw(csv_path: str | Path) -> pd.DataFrame:
    """Read CSV with automatic separator detection."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"SRAG CSV not found: {path}")

    logger.info("Reading %s …", path)
    # DATASUS files use semicolon as separator and latin-1 encoding
    df = pd.read_csv(
        path,
        sep=";",
        encoding="latin-1",
        low_memory=False,
        dtype=str,
    )
    logger.info("Raw shape: %s", df.shape)
    return df


def _select_cols(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only columns present in the file from our candidate list."""
    available = [c for c in CANDIDATE_COLS if c in df.columns]
    missing = set(REQUIRED_COLS) - set(available)
    if missing:
        logger.warning("Required columns not found in file: %s", missing)
    return df[available].copy()


def _parse_dates(df: pd.DataFrame) -> pd.DataFrame:
    for col in DATE_COLS:
        if col in df.columns:
            # DATASUS files may use ISO-8601 (2019-07-22T00:00:00.000Z) or DD/MM/YYYY
            df[col] = pd.to_datetime(df[col], utc=True, errors="coerce").dt.tz_localize(None)
            # fallback for files that are already naive
            if df[col].isna().all():
                df[col] = pd.to_datetime(df[col], dayfirst=True, errors="coerce")
    return df


def _cast_numerics(df: pd.DataFrame) -> pd.DataFrame:
    for col in ["EVOLUCAO", "UTI", "VACINA_COV", "CLASSI_FIN"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def _drop_invalid_notifications(df: pd.DataFrame) -> pd.DataFrame:
    from datetime import date
    before = len(df)
    df = df.dropna(subset=["DT_NOTIFIC"])
    # Drop clearly erroneous dates: before 2010 or in the future
    today = pd.Timestamp(date.today())
    df = df[(df["DT_NOTIFIC"] >= "2010-01-01") & (df["DT_NOTIFIC"] <= today)]
    logger.info("Dropped %d records without valid notification date.", before - len(df))
    return df


def preprocess(csv_path: str | Path) -> pd.DataFrame:
    """Full pipeline: load → select → parse → clean."""
    df = load_raw(csv_path)
    df = _select_cols(df)
    df = _parse_dates(df)
    df = _cast_numerics(df)
    df = _drop_invalid_notifications(df)
    logger.info("Processed shape: %s", df.shape)
    return df


def save_processed(df: pd.DataFrame, out_path: str | Path) -> Path:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)
    logger.info("Saved processed data to %s", out)
    return out
