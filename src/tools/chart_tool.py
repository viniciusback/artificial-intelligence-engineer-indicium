"""
LangChain tool: generate charts from SRAG time-series data.

Saves PNG files to outputs/charts/ and returns the file paths.
"""

import logging
import os
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")  # non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from langchain_core.tools import tool

logger = logging.getLogger(__name__)

OUTPUT_DIR = Path("outputs/charts")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

_STYLE = {
    "figure.facecolor": "#F8FAFC",
    "axes.facecolor": "#F8FAFC",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.4,
    "font.family": "DejaVu Sans",
}


def _apply_style() -> None:
    plt.rcParams.update(_STYLE)


@tool
def generate_daily_cases_chart(dates: list[str], counts: list[int]) -> dict[str, Any]:
    """
    Generate a bar chart of daily SRAG cases for the last 30 days.

    Args:
        dates: List of date strings (YYYY-MM-DD).
        counts: List of case counts corresponding to each date.

    Returns:
        dict with 'chart_path' (absolute path to the saved PNG).
    """
    if not dates or not counts:
        return {"error": "No data provided for daily chart."}

    import datetime
    _apply_style()
    fig, ax = plt.subplots(figsize=(12, 5))

    dt_dates = [datetime.date.fromisoformat(d) for d in dates]
    ax.bar(dt_dates, counts, color="#3B82F6", edgecolor="white", linewidth=0.5, width=0.8)

    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(interval=1))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha="right")

    ax.set_title("Casos Diários de SRAG — Últimos 30 Dias", fontsize=14, fontweight="bold", pad=12)
    ax.set_xlabel("Data de Notificação")
    ax.set_ylabel("Número de Casos")

    total = sum(counts)
    ax.annotate(
        f"Total no período: {total:,}",
        xy=(0.02, 0.95),
        xycoords="axes fraction",
        fontsize=10,
        color="#374151",
    )

    plt.tight_layout()
    out = OUTPUT_DIR / "daily_cases_30d.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)

    logger.info("Daily chart saved: %s", out)
    return {"chart_path": str(out.resolve()), "chart_type": "daily_cases_30d"}


@tool
def generate_monthly_cases_chart(months: list[str], counts: list[int]) -> dict[str, Any]:
    """
    Generate a line+area chart of monthly SRAG cases for the last 12 months.

    Args:
        months: List of month strings (YYYY-MM).
        counts: List of case counts corresponding to each month.

    Returns:
        dict with 'chart_path' (absolute path to the saved PNG).
    """
    if not months or not counts:
        return {"error": "No data provided for monthly chart."}

    _apply_style()
    fig, ax = plt.subplots(figsize=(12, 5))

    x = range(len(months))
    ax.fill_between(x, counts, alpha=0.15, color="#10B981")
    ax.plot(x, counts, color="#10B981", linewidth=2.5, marker="o", markersize=6)

    for i, (m, c) in enumerate(zip(months, counts)):
        ax.annotate(
            f"{c:,}",
            xy=(i, c),
            xytext=(0, 8),
            textcoords="offset points",
            ha="center",
            fontsize=8,
            color="#374151",
        )

    ax.set_xticks(list(x))
    ax.set_xticklabels(months, rotation=45, ha="right", fontsize=9)
    ax.set_title("Casos Mensais de SRAG — Últimos 12 Meses", fontsize=14, fontweight="bold", pad=12)
    ax.set_xlabel("Mês")
    ax.set_ylabel("Número de Casos")

    plt.tight_layout()
    out = OUTPUT_DIR / "monthly_cases_12m.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)

    logger.info("Monthly chart saved: %s", out)
    return {"chart_path": str(out.resolve()), "chart_type": "monthly_cases_12m"}
