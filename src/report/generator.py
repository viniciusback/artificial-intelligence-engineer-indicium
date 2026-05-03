"""
Generate the final HTML and plain-text report files.

Takes the agent output dict and produces:
  - outputs/reports/srag_report_<date>.html  (rich HTML with embedded charts)
  - outputs/reports/srag_report_<date>.md    (Markdown version)
  - logs/audit_<date>.json                   (full audit trail)
"""

import base64
import json
import logging
from datetime import date
from pathlib import Path

logger = logging.getLogger(__name__)

OUTPUT_DIR = Path("outputs/reports")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR = Path("logs")
LOGS_DIR.mkdir(parents=True, exist_ok=True)


def _encode_image(path: str) -> str:
    """Base64-encode a PNG for inline embedding in HTML."""
    try:
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode()
    except Exception as exc:
        logger.warning("Could not encode image %s: %s", path, exc)
        return ""


def _build_html(report_md: str, chart_paths: list[str]) -> str:
    today = date.today().strftime("%d/%m/%Y")

    charts_html = ""
    for path in chart_paths:
        encoded = _encode_image(path)
        if encoded:
            alt = Path(path).stem.replace("_", " ").title()
            charts_html += f"""
            <figure>
                <img src="data:image/png;base64,{encoded}" alt="{alt}" style="max-width:100%;border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,.12)">
                <figcaption>{alt}</figcaption>
            </figure>
            """

    # Convert simple markdown to HTML (headings, bold)
    import re
    html_body = report_md
    html_body = re.sub(r"^## (.+)$", r"<h2>\1</h2>", html_body, flags=re.MULTILINE)
    html_body = re.sub(r"^### (.+)$", r"<h3>\1</h3>", html_body, flags=re.MULTILINE)
    html_body = re.sub(r"^# (.+)$", r"<h1>\1</h1>", html_body, flags=re.MULTILINE)
    html_body = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html_body)
    html_body = re.sub(r"\*(.+?)\*", r"<em>\1</em>", html_body)
    html_body = html_body.replace("\n", "<br>")

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Relatório SRAG — Indicium HealthCare Inc.</title>
<style>
  body {{font-family:'Segoe UI',Arial,sans-serif;max-width:900px;margin:0 auto;padding:2rem;color:#1F2937;background:#F9FAFB}}
  h1 {{color:#1D4ED8;border-bottom:2px solid #DBEAFE;padding-bottom:.5rem}}
  h2 {{color:#1E40AF;margin-top:2rem}}
  h3 {{color:#2563EB}}
  .header {{background:linear-gradient(135deg,#1D4ED8,#3B82F6);color:#fff;padding:2rem;border-radius:12px;margin-bottom:2rem}}
  .header h1 {{color:#fff;border:none}}
  .header p {{opacity:.85;margin:0}}
  .metric-card {{background:#fff;border:1px solid #E5E7EB;border-radius:10px;padding:1.5rem;margin:.75rem 0;box-shadow:0 1px 3px rgba(0,0,0,.06)}}
  .metric-value {{font-size:2rem;font-weight:700;color:#1D4ED8}}
  figure {{text-align:center;margin:2rem 0}}
  figcaption {{color:#6B7280;font-size:.875rem;margin-top:.5rem}}
  .footer {{margin-top:3rem;border-top:1px solid #E5E7EB;padding-top:1rem;color:#9CA3AF;font-size:.8rem}}
</style>
</head>
<body>
<div class="header">
  <h1>Relatório de Vigilância Epidemiológica — SRAG</h1>
  <p>Gerado em {today} &nbsp;|&nbsp; Indicium HealthCare Inc. &nbsp;|&nbsp; Powered by AI Agent</p>
</div>

<div id="report-content">
{html_body}
</div>

<section id="charts">
<h2>Gráficos</h2>
{charts_html}
</section>

<div class="footer">
  Dados: Open DATASUS — SRAG Hospitalizado (SIVEP-Gripe).<br>
  Este relatório foi gerado automaticamente por um agente de IA. As métricas refletem os dados disponíveis
  na data de geração e não substituem análise epidemiológica especializada.
</div>
</body>
</html>"""


def save_report(agent_output: dict) -> dict[str, str]:
    """
    Persist the report and audit log.

    Args:
        agent_output: dict returned by orchestrator.run_agent()

    Returns:
        dict with keys 'html_path', 'md_path', 'audit_path'.
    """
    today_str = date.today().isoformat()
    report_text: str = agent_output.get("report", "")
    chart_paths: list[str] = agent_output.get("chart_paths", [])
    audit_log: list[dict] = agent_output.get("audit_log", [])

    # Markdown
    md_path = OUTPUT_DIR / f"srag_report_{today_str}.md"
    md_path.write_text(report_text, encoding="utf-8")
    logger.info("Markdown report saved: %s", md_path)

    # HTML
    html = _build_html(report_text, chart_paths)
    html_path = OUTPUT_DIR / f"srag_report_{today_str}.html"
    html_path.write_text(html, encoding="utf-8")
    logger.info("HTML report saved: %s", html_path)

    # Audit JSON
    audit_path = LOGS_DIR / f"audit_{today_str}.json"
    with open(audit_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "date": today_str,
                "report_valid": agent_output.get("report_valid"),
                "missing_sections": agent_output.get("missing_sections"),
                "chart_paths": chart_paths,
                "audit_log": audit_log,
            },
            f,
            ensure_ascii=False,
            indent=2,
            default=str,
        )
    logger.info("Audit log saved: %s", audit_path)

    return {
        "html_path": str(html_path.resolve()),
        "md_path": str(md_path.resolve()),
        "audit_path": str(audit_path.resolve()),
    }
