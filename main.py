"""
Entry point for the SRAG AI Report Agent.

Usage:
    python main.py

Environment variables (set in .env):
    ANTHROPIC_API_KEY  — required
    TAVILY_API_KEY     — required for news search
    SRAG_CSV_PATH      — path to the SRAG DATASUS CSV file
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from src.agent.audit import setup_logging, log_event
from src.database.setup import setup as db_setup
from src.agent.orchestrator import run_agent
from src.report.generator import save_report

import logging
logger = logging.getLogger(__name__)


def main() -> None:
    setup_logging()

    csv_path = os.getenv("SRAG_CSV_PATH", "data/raw/INFLUD25-31-12-2025.csv")

    if not Path(csv_path).exists():
        print(
            f"\n[ERRO] Arquivo CSV não encontrado: {csv_path}\n"
            "Faça o download em: https://opendatasus.saude.gov.br/dataset/srag-2021-a-2025\n"
            "e configure SRAG_CSV_PATH no arquivo .env\n"
        )
        sys.exit(1)

    print("Inicializando banco de dados SRAG …")
    log_event("startup", {"csv_path": csv_path})
    db_setup(csv_path)

    print("Executando agente … (pode levar alguns minutos)\n")
    result = run_agent("Gere o relatório completo e detalhado de SRAG.")
    log_event("agent_finished", {
        "report_valid": result["report_valid"],
        "missing_sections": result["missing_sections"],
        "chart_count": len(result["chart_paths"]),
    })

    paths = save_report(result)

    print("\n" + "=" * 60)
    print("Relatório gerado com sucesso!")
    print(f"  HTML  : {paths['html_path']}")
    print(f"  MD    : {paths['md_path']}")
    print(f"  Audit : {paths['audit_path']}")
    if not result["report_valid"]:
        print(f"  AVISO : Seções ausentes no relatório: {result['missing_sections']}")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
