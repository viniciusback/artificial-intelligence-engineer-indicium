"""
LangChain tool: query the SRAG DuckDB table to compute report metrics.

Each public function returns a structured dict that the agent can
include verbatim in the final report.
"""

import logging
from datetime import timedelta
from typing import Any

import pandas as pd
from langchain_core.tools import tool

from src.database import setup as db

logger = logging.getLogger(__name__)

TABLE = "srag"


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _safe_rate(numerator: float, denominator: float, pct: bool = True) -> float:
    if denominator == 0:
        return 0.0
    rate = numerator / denominator
    return round(rate * 100 if pct else rate, 4)


# ---------------------------------------------------------------------------
# LangChain tools
# ---------------------------------------------------------------------------

@tool
def get_case_increase_rate() -> dict[str, Any]:
    """
    Calculate the weekly case increase rate for SRAG.

    Compares the number of new notifications in the last 7 days
    against the previous 7-day window.

    Returns a dict with current_week_cases, previous_week_cases,
    increase_rate_pct and period labels.
    """
    today = pd.Timestamp(_dataset_reference_date()).date()
    w1_start = (today - timedelta(days=7)).isoformat()
    w2_start = (today - timedelta(days=14)).isoformat()
    w1_end = today.isoformat()
    w2_end = (today - timedelta(days=7)).isoformat()

    sql_curr = f"""
        SELECT COUNT(*) AS n FROM {TABLE}
        WHERE DT_NOTIFIC >= '{w1_start}' AND DT_NOTIFIC < '{w1_end}'
    """
    sql_prev = f"""
        SELECT COUNT(*) AS n FROM {TABLE}
        WHERE DT_NOTIFIC >= '{w2_start}' AND DT_NOTIFIC < '{w2_end}'
    """

    curr = db.query(sql_curr)["n"].iloc[0]
    prev = db.query(sql_prev)["n"].iloc[0]

    if prev == 0:
        rate = None
        interpretation = "Sem dados suficientes na semana anterior para calcular variação."
    else:
        rate = float(round((curr - prev) / prev * 100, 2))
        interpretation = (
            f"{'Aumento' if rate >= 0 else 'Redução'} de {abs(rate):.2f}% em relação à semana anterior."
        )

    logger.info("Case increase rate: curr=%d prev=%d rate=%s", curr, prev, rate)
    return {
        "metric": "taxa_aumento_casos",
        "current_week_cases": int(curr),
        "previous_week_cases": int(prev),
        "increase_rate_pct": rate,
        "period_current": f"{w1_start} a {w1_end}",
        "period_previous": f"{w2_start} a {w2_end}",
        "interpretation": interpretation,
    }


@tool
def get_mortality_rate() -> dict[str, Any]:
    """
    Calculate the SRAG case fatality rate (CFR).

    Uses EVOLUCAO field: 2 = death, 1 = recovery.
    Ignores records with EVOLUCAO = 9 (unknown).

    Returns total cases with known outcome, deaths, and CFR percentage.
    """
    sql = f"""
        SELECT
            COUNT(*) FILTER (WHERE EVOLUCAO IN (1, 2)) AS total_known,
            COUNT(*) FILTER (WHERE EVOLUCAO = 2)       AS deaths,
            COUNT(*) FILTER (WHERE EVOLUCAO = 1)       AS recoveries
        FROM {TABLE}
    """
    row = db.query(sql).iloc[0]
    total = int(row["total_known"])
    deaths = int(row["deaths"])
    cfr = _safe_rate(deaths, total)

    logger.info("Mortality: total=%d deaths=%d cfr=%.2f%%", total, deaths, cfr)
    return {
        "metric": "taxa_mortalidade",
        "total_cases_known_outcome": total,
        "deaths": deaths,
        "recoveries": int(row["recoveries"]),
        "case_fatality_rate_pct": cfr,
        "interpretation": (
            f"De {total:,} casos com desfecho registrado, {deaths:,} evoluíram "
            f"para óbito — taxa de mortalidade de {cfr:.2f}%."
        ),
    }


@tool
def get_icu_occupancy_rate() -> dict[str, Any]:
    """
    Calculate the ICU admission rate among SRAG hospitalised patients.

    Uses UTI field: 1 = admitted to ICU, 2 = not admitted.
    Ignores records with UTI = 9 (unknown).

    Returns total hospitalised (known ICU status), ICU admissions,
    and ICU rate percentage.
    """
    sql = f"""
        SELECT
            COUNT(*) FILTER (WHERE UTI IN (1, 2)) AS total_known,
            COUNT(*) FILTER (WHERE UTI = 1)       AS icu_admissions
        FROM {TABLE}
    """
    row = db.query(sql).iloc[0]
    total = int(row["total_known"])
    icu = int(row["icu_admissions"])
    rate = _safe_rate(icu, total)

    logger.info("ICU: total=%d icu=%d rate=%.2f%%", total, icu, rate)
    return {
        "metric": "taxa_ocupacao_uti",
        "total_hospitalised_known_icu": total,
        "icu_admissions": icu,
        "icu_rate_pct": rate,
        "interpretation": (
            f"{icu:,} de {total:,} pacientes com SRAG foram internados em UTI "
            f"({rate:.2f}% dos casos com informação disponível)."
        ),
    }


@tool
def get_vaccination_rate() -> dict[str, Any]:
    """
    Calculate the vaccination rate among SRAG hospitalised patients.

    Uses VACINA_COV field: 1 = vaccinated, 2 = not vaccinated.
    Ignores records with VACINA_COV = 9 (unknown/ignored).

    Returns total with known vaccination status, vaccinated count,
    and vaccination rate percentage.
    """
    sql = f"""
        SELECT
            COUNT(*) FILTER (WHERE VACINA_COV IN (1, 2)) AS total_known,
            COUNT(*) FILTER (WHERE VACINA_COV = 1)       AS vaccinated
        FROM {TABLE}
    """
    row = db.query(sql).iloc[0]
    total = int(row["total_known"])
    vacc = int(row["vaccinated"])
    rate = _safe_rate(vacc, total)

    logger.info("Vaccination: total=%d vaccinated=%d rate=%.2f%%", total, vacc, rate)
    return {
        "metric": "taxa_vacinacao",
        "total_with_known_vaccination": total,
        "vaccinated": vacc,
        "not_vaccinated": total - vacc,
        "vaccination_rate_pct": rate,
        "note": "Taxa calculada sobre pacientes internados por SRAG, não sobre a população geral.",
        "interpretation": (
            f"{vacc:,} de {total:,} pacientes internados por SRAG tinham vacinação "
            f"contra COVID-19 registrada ({rate:.2f}%)."
        ),
    }


def _dataset_reference_date() -> str:
    """
    Return the reference 'end date' for time-series queries.

    Uses the 95th-percentile notification date so that a handful of
    late-arriving outlier records don't shift the window into a sparse zone.
    """
    result = db.query(
        f"SELECT PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY DT_NOTIFIC) AS ref_date FROM {TABLE}"
    )
    return str(result["ref_date"].iloc[0])[:10]  # keep only date part


@tool
def get_daily_cases_last_30_days() -> dict[str, Any]:
    """
    Return the daily case count for the last 30 days relative to the most
    recent record in the dataset (not today's calendar date).

    Returns a dict with 'dates' and 'counts' lists for chart generation.
    """
    max_date = pd.Timestamp(_dataset_reference_date())
    cutoff = (max_date - timedelta(days=30)).date().isoformat()
    max_date_str = max_date.date().isoformat()

    sql = f"""
        SELECT
            CAST(DT_NOTIFIC AS DATE) AS notification_date,
            COUNT(*) AS cases
        FROM {TABLE}
        WHERE DT_NOTIFIC >= '{cutoff}' AND DT_NOTIFIC <= '{max_date_str}'
        GROUP BY notification_date
        ORDER BY notification_date
    """
    df = db.query(sql)
    logger.info("Daily cases (30d from %s): %d rows", max_date_str, len(df))
    return {
        "metric": "casos_diarios_30d",
        "reference_date": max_date_str,
        "dates": df["notification_date"].astype(str).tolist(),
        "counts": df["cases"].tolist(),
    }


@tool
def get_monthly_cases_last_12_months() -> dict[str, Any]:
    """
    Return the monthly case count for the last 12 months relative to the most
    recent record in the dataset (not today's calendar date).

    Returns a dict with 'months' (YYYY-MM) and 'counts' lists.
    """
    max_date = pd.Timestamp(_dataset_reference_date())
    cutoff = (max_date - pd.DateOffset(months=12)).date().isoformat()
    max_date_str = max_date.date().isoformat()

    sql = f"""
        SELECT
            STRFTIME(DT_NOTIFIC, '%Y-%m') AS month,
            COUNT(*) AS cases
        FROM {TABLE}
        WHERE DT_NOTIFIC >= '{cutoff}' AND DT_NOTIFIC <= '{max_date_str}'
        GROUP BY month
        ORDER BY month
    """
    df = db.query(sql)
    logger.info("Monthly cases (12m from %s): %d rows", max_date_str, len(df))
    return {
        "metric": "casos_mensais_12m",
        "reference_date": max_date_str,
        "months": df["month"].tolist(),
        "counts": df["cases"].tolist(),
    }
