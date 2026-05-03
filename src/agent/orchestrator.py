"""
Main LangGraph agent orchestrator for the SRAG report.

Architecture:
  ┌─────────────────────────────────────────────────────┐
  │                   LangGraph Graph                   │
  │                                                     │
  │  START → agent_node ←──────────────────────────┐   │
  │              │                                  │   │
  │         (tool call?)                            │   │
  │              │ yes                              │   │
  │              ▼                                  │   │
  │          tool_node ─────────────────────────────┘   │
  │              │ no more tools                        │
  │              ▼                                      │
  │            END                                      │
  └─────────────────────────────────────────────────────┘

The agent has access to:
  - get_case_increase_rate
  - get_mortality_rate
  - get_icu_occupancy_rate
  - get_vaccination_rate
  - get_daily_cases_last_30_days
  - get_monthly_cases_last_12_months
  - search_srag_news
  - generate_daily_cases_chart
  - generate_monthly_cases_chart
"""

import json
import logging
import os
import re
from datetime import date
from functools import lru_cache
from typing import Annotated, Any

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from typing_extensions import TypedDict

from src.agent.guardrails import (
    check_rate_limit,
    redact_pii,
    validate_input,
    validate_report,
)
from src.tools.chart_tool import generate_daily_cases_chart, generate_monthly_cases_chart
from src.tools.database_tool import (
    get_case_increase_rate,
    get_daily_cases_last_30_days,
    get_icu_occupancy_rate,
    get_monthly_cases_last_12_months,
    get_mortality_rate,
    get_vaccination_rate,
)
from src.tools.news_tool import search_srag_news

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Agent state
# ---------------------------------------------------------------------------

class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    chart_paths: list[str]
    audit_log: list[dict]


# ---------------------------------------------------------------------------
# Tools registry
# ---------------------------------------------------------------------------

ALL_TOOLS = [
    get_case_increase_rate,
    get_mortality_rate,
    get_icu_occupancy_rate,
    get_vaccination_rate,
    get_daily_cases_last_30_days,
    get_monthly_cases_last_12_months,
    search_srag_news,
    generate_daily_cases_chart,
    generate_monthly_cases_chart,
]

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

def _build_system_prompt() -> str:
    return f"""Você é um agente especialista em epidemiologia responsável por gerar relatórios \
sobre Síndrome Respiratória Aguda Grave (SRAG) para a Indicium HealthCare Inc.

Data de hoje: {date.today().isoformat()}

Sua tarefa é gerar um relatório completo em português com as seguintes seções obrigatórias:

1. **Taxa de Aumento de Casos** — variação percentual na última semana
2. **Taxa de Mortalidade** — percentual de óbitos entre casos com desfecho registrado
3. **Taxa de Ocupação de UTI** — percentual de pacientes internados em UTI
4. **Taxa de Vacinação** — percentual de pacientes vacinados contra COVID-19
5. **Contexto e Notícias Recentes** — embasamento com notícias em tempo real
6. **Gráficos** — mencione os gráficos gerados (casos diários 30d e mensais 12m)
7. **Conclusão** — síntese do cenário epidemiológico atual

**Instruções operacionais:**
- Use as ferramentas disponíveis para obter TODAS as métricas antes de redigir o relatório.
- Busque notícias sobre SRAG para contextualizar cada métrica.
- Gere os dois gráficos ANTES de redigir o relatório.
- Apresente cada métrica com valor numérico e interpretação qualitativa.
- Use linguagem clara, acessível a profissionais de saúde não especialistas em dados.
- Indique limitações dos dados quando pertinente (ex: campos com preenchimento ignorado).
- NÃO inclua dados individuais de pacientes — apenas agregados.
"""


# ---------------------------------------------------------------------------
# Graph nodes
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _build_llm() -> ChatAnthropic:
    """Build and cache the LLM client. Called once per process."""
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if not api_key:
        raise EnvironmentError("ANTHROPIC_API_KEY não configurada no .env")
    return ChatAnthropic(
        model="claude-sonnet-4-6",
        api_key=api_key,
        temperature=0.2,
        max_tokens=8192,
    ).bind_tools(ALL_TOOLS)


def agent_node(state: AgentState) -> AgentState:
    """Call the LLM with the current message history."""
    check_rate_limit()

    llm = _build_llm()
    messages = [SystemMessage(content=_build_system_prompt())] + state["messages"]
    response: AIMessage = llm.invoke(messages)

    audit_entry = {
        "step": "agent_node",
        "tool_calls": [tc["name"] for tc in (response.tool_calls or [])],
        "tokens": response.usage_metadata if hasattr(response, "usage_metadata") else None,
    }
    logger.info("Agent node audit: %s", audit_entry)

    return {
        "messages": [response],
        "chart_paths": state.get("chart_paths", []),
        "audit_log": state.get("audit_log", []) + [audit_entry],
    }


def tool_node_wrapper(state: AgentState) -> AgentState:
    """Execute tool calls and apply PII redaction to outputs."""
    check_rate_limit()

    # Capture which tools are being called before execution
    last_msg = state["messages"][-1]
    tools_invoked = [tc["name"] for tc in (last_msg.tool_calls or [])] if isinstance(last_msg, AIMessage) else []

    tool_executor = ToolNode(ALL_TOOLS)
    result = tool_executor.invoke(state)

    # Redact PII and collect chart paths from tool outputs
    safe_messages = []
    chart_paths = list(state.get("chart_paths", []))
    for msg in result.get("messages", []):
        content = redact_pii(str(msg.content)) if hasattr(msg, "content") else ""
        for match in re.findall(r'"chart_path"\s*:\s*"([^"]+)"', content):
            if match not in chart_paths:
                chart_paths.append(match)
        safe_messages.append(msg)

    audit_entry = {
        "step": "tool_node",
        "tools_invoked": tools_invoked,
        "tool_results_count": len(safe_messages),
        "chart_paths_collected": chart_paths,
    }
    logger.info("Tool node audit: %s", audit_entry)

    return {
        "messages": safe_messages,
        "chart_paths": chart_paths,
        "audit_log": state.get("audit_log", []) + [audit_entry],
    }


def should_continue(state: AgentState) -> str:
    last = state["messages"][-1]
    if isinstance(last, AIMessage) and last.tool_calls:
        return "tools"
    return END


# ---------------------------------------------------------------------------
# Graph assembly
# ---------------------------------------------------------------------------

def build_graph() -> StateGraph:
    graph = StateGraph(AgentState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tool_node_wrapper)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")
    return graph.compile()


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def run_agent(user_request: str = "Gere o relatório completo de SRAG.") -> dict[str, Any]:
    """
    Run the SRAG report agent and return the final state.

    Returns a dict with:
      - 'report': the final text report
      - 'chart_paths': list of generated chart file paths
      - 'audit_log': full list of audit entries
    """
    safe_input = validate_input(user_request)
    logger.info("Agent started. Input: %s", safe_input)

    graph = build_graph()
    initial_state: AgentState = {
        "messages": [HumanMessage(content=safe_input)],
        "chart_paths": [],
        "audit_log": [],
    }

    final_state = graph.invoke(initial_state)

    # Extract final report text from last AI message
    report_text = ""
    for msg in reversed(final_state["messages"]):
        if isinstance(msg, AIMessage) and msg.content:
            report_text = str(msg.content)
            break

    is_valid, missing = validate_report(report_text)
    if not is_valid:
        logger.warning("Report validation: missing sections %s", missing)

    logger.info("Agent completed. Report length: %d chars", len(report_text))
    return {
        "report": report_text,
        "chart_paths": final_state.get("chart_paths", []),
        "audit_log": final_state.get("audit_log", []),
        "report_valid": is_valid,
        "missing_sections": missing,
    }
