"""
Generate the architecture diagram PDF for the SRAG AI Agent.

Run:
    python generate_diagram.py

Output: outputs/architecture_diagram.pdf
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import matplotlib.patheffects as pe

OUTPUT = Path("outputs/architecture_diagram.pdf")
OUTPUT.parent.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Colour palette
# ---------------------------------------------------------------------------
C = {
    "agent":   "#1D4ED8",
    "llm":     "#7C3AED",
    "tool":    "#0F766E",
    "db":      "#B45309",
    "news":    "#BE185D",
    "report":  "#1D6EB4",
    "audit":   "#374151",
    "guard":   "#DC2626",
    "bg":      "#F1F5F9",
    "edge":    "#94A3B8",
    "text":    "#FFFFFF",
    "dark":    "#1E293B",
}

def box(ax, x, y, w, h, label, sublabel="", color="#1D4ED8", fontsize=9):
    patch = FancyBboxPatch(
        (x - w / 2, y - h / 2), w, h,
        boxstyle="round,pad=0.02",
        facecolor=color,
        edgecolor="white",
        linewidth=1.5,
        zorder=3,
    )
    ax.add_patch(patch)
    ax.text(x, y + (0.03 if sublabel else 0), label,
            ha="center", va="center", fontsize=fontsize,
            fontweight="bold", color=C["text"], zorder=4, wrap=True)
    if sublabel:
        ax.text(x, y - 0.07, sublabel,
                ha="center", va="center", fontsize=7,
                color=C["text"], alpha=0.85, zorder=4)


def arrow(ax, x1, y1, x2, y2, label="", color="#94A3B8"):
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(
            arrowstyle="-|>",
            color=color,
            lw=1.5,
            connectionstyle="arc3,rad=0.0",
        ),
        zorder=2,
    )
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(mx, my + 0.03, label, ha="center", va="bottom",
                fontsize=7, color=C["dark"], zorder=5)


def main():
    fig, ax = plt.subplots(figsize=(14, 10))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.patch.set_facecolor(C["bg"])
    ax.set_facecolor(C["bg"])

    # Title
    ax.text(0.5, 0.96, "Arquitetura da Solução — SRAG AI Report Agent",
            ha="center", va="center", fontsize=14, fontweight="bold", color=C["dark"])
    ax.text(0.5, 0.925, "Indicium HealthCare Inc. · Proof of Concept",
            ha="center", va="center", fontsize=10, color="#64748B")

    # ── Guardrails (top) ───────────────────────────────────────────────────
    box(ax, 0.5, 0.90, 0.32, 0.075,
        "Guardrails", "input validation · PII redaction · rate limit",
        color=C["guard"], fontsize=9)
    arrow(ax, 0.5, 0.862, 0.5, 0.795, "validated input", color="#DC2626")

    # ── Orchestrator (centre) ──────────────────────────────────────────────
    box(ax, 0.5, 0.745, 0.22, 0.095,
        "Agente Orquestrador", "LangGraph · ReAct", color=C["agent"], fontsize=10)

    # ── LLM ───────────────────────────────────────────────────────────────
    box(ax, 0.5, 0.575, 0.20, 0.085,
        "LLM (Claude)", "claude-sonnet-4-6", color=C["llm"], fontsize=9)
    arrow(ax, 0.5, 0.697, 0.5, 0.618, "invoke / respond", color=C["llm"])

    # ── Tools left ────────────────────────────────────────────────────────
    left_tools = [
        (0.11, 0.775, "get_case_increase_rate"),
        (0.11, 0.650, "get_mortality_rate"),
        (0.11, 0.525, "get_icu_occupancy_rate"),
        (0.11, 0.400, "get_vaccination_rate"),
    ]
    for tx, ty, tlabel in left_tools:
        box(ax, tx, ty, 0.195, 0.080, tlabel, color=C["tool"], fontsize=8)
        arrow(ax, 0.39, 0.745, tx + 0.098, ty, color=C["edge"])

    # ── Tools right ───────────────────────────────────────────────────────
    right_tools = [
        (0.89, 0.775, "get_daily_cases_30d"),
        (0.89, 0.650, "get_monthly_cases_12m"),
        (0.89, 0.525, "search_srag_news"),
        (0.89, 0.400, "generate_charts"),
    ]
    for tx, ty, tlabel in right_tools:
        box(ax, tx, ty, 0.195, 0.080, tlabel, color=C["tool"], fontsize=8)
        arrow(ax, 0.61, 0.745, tx - 0.098, ty, color=C["edge"])

    # ── Data sources ───────────────────────────────────────────────────────
    box(ax, 0.16, 0.235, 0.24, 0.090,
        "DuckDB (SRAG)", "Open DATASUS CSV", color=C["db"], fontsize=9)
    arrow(ax, 0.11, 0.360, 0.16, 0.280, "SQL", color=C["db"])

    box(ax, 0.84, 0.235, 0.24, 0.090,
        "Tavily News API", "Notícias em Tempo Real", color=C["news"], fontsize=9)
    arrow(ax, 0.89, 0.360, 0.84, 0.280, "search()", color=C["news"])

    # ── Report output ──────────────────────────────────────────────────────
    box(ax, 0.34, 0.085, 0.20, 0.090,
        "Relatório HTML/MD", "outputs/reports/", color=C["report"], fontsize=8)
    arrow(ax, 0.44, 0.697, 0.36, 0.130, "save_report()", color=C["report"])

    # ── Audit log ──────────────────────────────────────────────────────────
    box(ax, 0.66, 0.085, 0.20, 0.090,
        "Audit Log JSON", "logs/audit_*.json", color=C["audit"], fontsize=8)
    arrow(ax, 0.56, 0.697, 0.64, 0.130, "log_event()", color=C["audit"])

    # ── Legend ─────────────────────────────────────────────────────────────
    legend_items = [
        (C["agent"], "Orquestrador (LangGraph)"),
        (C["llm"],   "LLM (Claude)"),
        (C["tool"],  "Ferramentas (Tools)"),
        (C["db"],    "Banco de Dados (DuckDB)"),
        (C["news"],  "Fonte de Notícias (Tavily)"),
        (C["guard"], "Guardrails"),
        (C["report"],"Saída (Relatório)"),
        (C["audit"], "Auditoria (Log)"),
    ]
    for i, (color, label) in enumerate(legend_items):
        xpos = 0.03 + (i % 4) * 0.245
        ypos = 0.025 - (i // 4) * 0.030
        patch = mpatches.Patch(facecolor=color, edgecolor="white", linewidth=1)
        ax.legend(
            handles=[patch], labels=[label],
            loc="lower left",
            bbox_to_anchor=(xpos, ypos + 0.01),
            frameon=False, fontsize=7,
            handlelength=1.2, handleheight=0.8,
        )

    plt.tight_layout(pad=0.5)
    fig.savefig(OUTPUT, format="pdf", bbox_inches="tight", dpi=200)
    plt.close(fig)
    print(f"Diagrama salvo em: {OUTPUT.resolve()}")


if __name__ == "__main__":
    main()
